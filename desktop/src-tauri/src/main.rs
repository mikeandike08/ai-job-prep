// AI Job Prep desktop launcher (vault: Decisions/ADR-008 Desktop Packaging.md).
//
// 1. Shows the splash page (../splash/index.html).
// 2. Runs the bundled `uv` once per launch: `uv sync` installs (or verifies) the Python
//    backend into <data>/AIJobPrep/runtime/venv. First launch downloads Python + deps.
// 3. Starts `jobprep-serve` on a free 127.0.0.1 port, serving the bundled frontend.
// 4. Points the window at it once /api/health answers.
// 5. On quit, asks the backend to shut down cleanly (so Kokoro stops too), then kills it.
// 6. Checks GitHub Releases for a signed update and offers to install it (Tauri updater).
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::collections::hash_map::RandomState;
use std::fs::{self, File};
use std::hash::{BuildHasher, Hasher};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use tauri::{AppHandle, Manager, RunEvent, Url, WebviewWindow};
use tauri_plugin_shell::{process::CommandEvent, ShellExt};

const HEALTH_TIMEOUT: Duration = Duration::from_secs(120);

struct Backend {
    child: Mutex<Option<Child>>,
    port: Mutex<Option<u16>>,
    token: String,
}

fn random_token() -> String {
    let mut out = String::new();
    for _ in 0..2 {
        let mut h = RandomState::new().build_hasher();
        h.write_u128(Instant::now().elapsed().as_nanos());
        out.push_str(&format!("{:016x}", h.finish()));
    }
    out
}

fn free_port() -> std::io::Result<u16> {
    Ok(TcpListener::bind("127.0.0.1:0")?.local_addr()?.port())
}

/// Same folder the backend uses by default (platformdirs, roaming on Windows).
fn data_dir(app: &AppHandle) -> PathBuf {
    app.path().data_dir().expect("no data dir").join("AIJobPrep")
}

fn venv_bin(venv: &Path, name: &str) -> PathBuf {
    if cfg!(windows) {
        venv.join("Scripts").join(format!("{name}.exe"))
    } else {
        venv.join("bin").join(name)
    }
}

/// The bundled uv sits next to our executable (Tauri strips the target-triple suffix).
fn bundled_uv() -> Option<PathBuf> {
    let exe = std::env::current_exe().ok()?;
    let p = exe.parent()?.join(format!("uv{}", std::env::consts::EXE_SUFFIX));
    p.exists().then_some(p)
}

fn http(port: u16, request: &str) -> Option<String> {
    let mut s = TcpStream::connect_timeout(
        &format!("127.0.0.1:{port}").parse().ok()?,
        Duration::from_millis(500),
    )
    .ok()?;
    s.set_read_timeout(Some(Duration::from_secs(2))).ok()?;
    s.write_all(request.as_bytes()).ok()?;
    let mut buf = String::new();
    s.read_to_string(&mut buf).ok()?;
    Some(buf)
}

fn healthy(port: u16) -> bool {
    http(port, "GET /api/health HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n")
        .map(|r| r.starts_with("HTTP/1.1 200") || r.starts_with("HTTP/1.0 200"))
        .unwrap_or(false)
}

fn js_string(s: &str) -> String {
    serde_json::to_string(s).unwrap_or_else(|_| "\"\"".into())
}

fn set_status(win: &WebviewWindow, text: &str) {
    let _ = win.eval(&format!("window.setStatus && window.setStatus({})", js_string(text)));
}

fn set_error(win: &WebviewWindow, text: &str) {
    let _ = win.eval(&format!("window.setError && window.setError({})", js_string(text)));
}

fn start_server(app: &AppHandle, win: &WebviewWindow) -> Result<(), String> {
    let data = data_dir(app);
    let venv = data.join("runtime").join("venv");
    let serve = venv_bin(&venv, "jobprep-serve");
    let resources = app.path().resource_dir().map_err(|e| e.to_string())?;
    let port = free_port().map_err(|e| e.to_string())?;
    let state = app.state::<Backend>();

    fs::create_dir_all(data.join("logs")).map_err(|e| e.to_string())?;
    let log = File::create(data.join("logs").join("backend.log")).map_err(|e| e.to_string())?;
    let log_err = log.try_clone().map_err(|e| e.to_string())?;

    let mut cmd = Command::new(&serve);
    cmd.args(["--host", "127.0.0.1", "--port", &port.to_string()])
        .env("JOBPREP_STATIC_DIR", resources.join("frontend"))
        .env("JOBPREP_SHUTDOWN_TOKEN", &state.token)
        .env("JOBPREP_PARENT_PID", std::process::id().to_string())
        .stdin(Stdio::null())
        .stdout(Stdio::from(log))
        .stderr(Stdio::from(log_err));
    if let Some(uv) = bundled_uv() {
        cmd.env("JOBPREP_UV_PATH", uv);
    }
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    }
    let child = cmd.spawn().map_err(|e| format!("Couldn't start the app engine: {e}"))?;
    *state.child.lock().unwrap() = Some(child);
    *state.port.lock().unwrap() = Some(port);

    set_status(win, "Starting…");
    let started = Instant::now();
    while started.elapsed() < HEALTH_TIMEOUT {
        if healthy(port) {
            let url = Url::parse(&format!("http://127.0.0.1:{port}/")).unwrap();
            win.navigate(url).map_err(|e| e.to_string())?;
            check_for_updates(app.clone());
            return Ok(());
        }
        if let Some(Ok(Some(status))) = state.child.lock().unwrap().as_mut().map(|c| c.try_wait()) {
            let log_path = data.join("logs").join("backend.log");
            // The engine prints one "JOBPREP_FATAL: ..." line for problems people can fix.
            if let Some(reason) = std::fs::read_to_string(&log_path).ok().and_then(|log| {
                log.lines()
                    .rev()
                    .find_map(|l| l.strip_prefix("JOBPREP_FATAL: ").map(str::to_string))
            }) {
                return Err(reason);
            }
            return Err(format!("The app engine stopped ({status}). See {}", log_path.display()));
        }
        std::thread::sleep(Duration::from_millis(300));
    }
    Err("The app engine took too long to start.".into())
}

fn launch(app: AppHandle) {
    let win = app.get_webview_window("main").expect("main window");
    let data = data_dir(&app);
    let venv = data.join("runtime").join("venv");
    let resources = match app.path().resource_dir() {
        Ok(r) => r,
        Err(e) => return set_error(&win, &e.to_string()),
    };
    let backend_dir = resources.join("backend");

    let sync = app
        .shell()
        .sidecar("uv")
        .map(|c| {
            c.args([
                "sync",
                "--project",
                &backend_dir.to_string_lossy(),
                "--frozen",
                "--no-dev",
                "--no-editable",
                "--python",
                "3.12",
            ])
            .env("UV_PROJECT_ENVIRONMENT", venv.to_string_lossy().to_string())
        })
        .and_then(|c| c.spawn());

    let (mut rx, _child) = match sync {
        Ok(pair) => pair,
        Err(e) => return set_error(&win, &format!("Couldn't run the installer: {e}")),
    };

    tauri::async_runtime::spawn(async move {
        set_status(&win, "Checking the app engine…");
        let mut tail = String::new();
        while let Some(event) = rx.recv().await {
            match event {
                CommandEvent::Stderr(line) | CommandEvent::Stdout(line) => {
                    let text = String::from_utf8_lossy(&line).trim().to_string();
                    if !text.is_empty() {
                        set_status(&win, &text);
                        tail = text;
                    }
                }
                CommandEvent::Terminated(p) => {
                    if p.code != Some(0) {
                        set_error(&win, &format!("Setup failed: {tail}"));
                        return;
                    }
                    let (app2, win2) = (app.clone(), win.clone());
                    std::thread::spawn(move || {
                        if let Err(e) = start_server(&app2, &win2) {
                            set_error(&win2, &e);
                        }
                    });
                    return;
                }
                _ => {}
            }
        }
    });
}

/// Ask the user before installing; the update must be signed with our updater key
/// (public key in tauri.conf.json). For testing: JOBPREP_UPDATE_URL overrides the feed and
/// JOBPREP_UPDATE_AUTO_INSTALL=1 installs without asking (the signature is still checked).
fn check_for_updates(app: AppHandle) {
    use tauri_plugin_dialog::{DialogExt, MessageDialogButtons};
    use tauri_plugin_updater::UpdaterExt;

    tauri::async_runtime::spawn(async move {
        let mut builder = app.updater_builder();
        if let Some(url) = std::env::var("JOBPREP_UPDATE_URL").ok().and_then(|u| Url::parse(&u).ok()) {
            builder = match builder.endpoints(vec![url]) {
                Ok(b) => b,
                Err(e) => return update_log(&app, &format!("bad update URL: {e}")),
            };
        }
        update_log(&app, &format!("checking for updates (current {})", app.package_info().version));
        let updater = match builder.build() {
            Ok(u) => u,
            Err(e) => return update_log(&app, &e.to_string()),
        };
        // Offline, private repo, or no newer version: stay quiet (log only).
        let update = match updater.check().await {
            Ok(Some(u)) => u,
            Ok(None) => return update_log(&app, "up to date"),
            Err(e) => return update_log(&app, &format!("check failed: {e}")),
        };
        update_log(&app, &format!("{} available", update.version));
        if std::env::var("JOBPREP_UPDATE_AUTO_INSTALL").as_deref() == Ok("1") {
            stop_backend(&app);
            match update.download_and_install(|_, _| {}, || {}).await {
                Ok(()) => app.restart(),
                Err(e) => update_log(&app, &format!("install failed: {e}")),
            }
            return;
        }
        let notes = update.body.clone().unwrap_or_default();
        let message = format!(
            "AI Job Prep {} is available (you have {}).\n\n{}",
            update.version, update.current_version, notes
        );
        let app2 = app.clone();
        app.dialog()
            .message(message)
            .title("Update available")
            .buttons(MessageDialogButtons::OkCancelCustom(
                "Update and restart".into(),
                "Later".into(),
            ))
            .show(move |install| {
                if !install {
                    return;
                }
                tauri::async_runtime::spawn(async move {
                    // Stop the engine first so its files aren't in use during the install.
                    stop_backend(&app2);
                    match update.download_and_install(|_, _| {}, || {}).await {
                        Ok(()) => app2.restart(),
                        Err(e) => update_log(&app2, &format!("install failed: {e}")),
                    }
                });
            });
    });
}

/// Append a line to <data>/AIJobPrep/logs/updater.log (a GUI app has nowhere to print).
fn update_log(app: &AppHandle, line: &str) {
    use std::io::Write;
    eprintln!("updater: {line}");
    let dir = data_dir(app).join("logs");
    let _ = std::fs::create_dir_all(&dir);
    if let Ok(mut f) = std::fs::OpenOptions::new().create(true).append(true).open(dir.join("updater.log")) {
        let secs = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map(|d| d.as_secs())
            .unwrap_or(0);
        let _ = writeln!(f, "{secs} {line}");
    }
}

fn stop_backend(app: &AppHandle) {
    let state = app.state::<Backend>();
    let port = *state.port.lock().unwrap();
    let mut guard = state.child.lock().unwrap();
    let Some(child) = guard.as_mut() else { return };
    if let Some(port) = port {
        let req = format!(
            "POST /api/system/shutdown HTTP/1.0\r\nHost: 127.0.0.1\r\nX-Shutdown-Token: {}\r\nContent-Length: 0\r\n\r\n",
            state.token
        );
        let _ = http(port, &req);
        let deadline = Instant::now() + Duration::from_secs(10);
        while Instant::now() < deadline {
            if let Ok(Some(_)) = child.try_wait() {
                *guard = None;
                return;
            }
            std::thread::sleep(Duration::from_millis(200));
        }
    }
    let _ = child.kill();
    let _ = child.wait();
    *guard = None;
}

fn main() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_updater::Builder::new().build())
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_process::init())
        .manage(Backend {
            child: Mutex::new(None),
            port: Mutex::new(None),
            token: random_token(),
        })
        .setup(|app| {
            launch(app.handle().clone());
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building AI Job Prep");

    app.run(|handle, event| {
        if let RunEvent::Exit = event {
            stop_backend(handle);
        }
    });
}
