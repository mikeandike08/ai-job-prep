# ruff: noqa: E501
"""Medium bank problems."""


def merge_intervals(intervals: list[list[int]]) -> list[list[int]]:
    out: list[list[int]] = []
    for start, end in sorted(intervals):
        if out and start <= out[-1][1]:
            out[-1][1] = max(out[-1][1], end)
        else:
            out.append([start, end])
    return out


def top_k_frequent(words: list[str], k: int) -> list[str]:
    counts: dict[str, int] = {}
    for w in words:
        counts[w] = counts.get(w, 0) + 1
    return sorted(counts, key=lambda w: (-counts[w], w))[:k]


def product_except_self(nums: list[int]) -> list[int]:
    n = len(nums)
    out = [1] * n
    left = 1
    for i in range(n):
        out[i] = left
        left *= nums[i]
    right = 1
    for i in range(n - 1, -1, -1):
        out[i] *= right
        right *= nums[i]
    return out


def longest_unique_substring(s: str) -> int:
    last: dict[str, int] = {}
    best = start = 0
    for i, ch in enumerate(s):
        if ch in last and last[ch] >= start:
            start = last[ch] + 1
        last[ch] = i
        best = max(best, i - start + 1)
    return best


def rate_limit(timestamps: list[int], limit: int, window: int) -> list[bool]:
    from collections import deque

    accepted: deque[int] = deque()
    out: list[bool] = []
    for t in timestamps:
        while accepted and accepted[0] <= t - window:
            accepted.popleft()
        if len(accepted) < limit:
            accepted.append(t)
            out.append(True)
        else:
            out.append(False)
    return out


def min_meeting_rooms(meetings: list[list[int]]) -> int:
    starts = sorted(m[0] for m in meetings)
    ends = sorted(m[1] for m in meetings)
    rooms = best = 0
    i = j = 0
    while i < len(starts):
        if starts[i] < ends[j]:
            rooms += 1
            best = max(best, rooms)
            i += 1
        else:
            rooms -= 1
            j += 1
    return best


def count_islands(grid: list[list[str]]) -> int:
    rows = len(grid)
    cols = len(grid[0]) if rows else 0
    seen = [[False] * cols for _ in range(rows)]
    islands = 0
    for r in range(rows):
        for c in range(cols):
            if grid[r][c] == "1" and not seen[r][c]:
                islands += 1
                stack = [(r, c)]
                seen[r][c] = True
                while stack:
                    y, x = stack.pop()
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = y + dy, x + dx
                        if (
                            0 <= ny < rows
                            and 0 <= nx < cols
                            and grid[ny][nx] == "1"
                            and not seen[ny][nx]
                        ):
                            seen[ny][nx] = True
                            stack.append((ny, nx))
    return islands


def coin_change(coins: list[int], amount: int) -> int:
    inf = amount + 1
    best = [0] + [inf] * amount
    for a in range(1, amount + 1):
        for c in coins:
            if c <= a:
                best[a] = min(best[a], best[a - c] + 1)
    return best[amount] if best[amount] <= amount else -1


PROBLEMS = [
    ({"id": "merge-intervals", "leetcode": {"number": 56, "slug": "merge-intervals", "variant": False}, "title": "Merge booking intervals", "tags": ["sorting", "intervals"],
      "statement": "Bookings are `[start, end]` pairs with start <= end. Merge every set of overlapping bookings (touching ones like [1,4] and [4,5] overlap) and return the merged bookings sorted by start.",
      "constraints": ["0 <= len(intervals) <= 10^4"],
      "signature": {"name": "merge_intervals", "params": [{"name": "intervals", "type": "int[][]"}], "returns": "int[][]"},
      "tests": [
          {"args": [[[1, 3], [2, 6], [8, 10], [15, 18]]], "expected": [[1, 6], [8, 10], [15, 18]], "visible": True},
          {"args": [[[1, 4], [4, 5]]], "expected": [[1, 5]], "visible": True},
          {"args": [[]], "expected": []},
          {"args": [[[5, 7], [1, 2]]], "expected": [[1, 2], [5, 7]]},
          {"args": [[[1, 10], [2, 3], [4, 5]]], "expected": [[1, 10]]},
          {"args": [[[2, 2], [2, 2]]], "expected": [[2, 2]]},
      ],
      "hints": ["Sort by start first.", "Extend the last merged interval or start a new one."],
      "expected_approach": "Sort then sweep; O(n log n) time, O(n) space."}, merge_intervals),
    ({"id": "top-k-words", "leetcode": {"number": 692, "slug": "top-k-frequent-words", "variant": True}, "title": "Top k frequent words", "tags": ["hash map", "heap", "sorting"],
      "statement": "Return the `k` most frequent words in `words`. Ties are broken alphabetically. Return them in any order.",
      "constraints": ["1 <= k <= number of distinct words"],
      "signature": {"name": "top_k_frequent", "params": [{"name": "words", "type": "string[]"}, {"name": "k", "type": "int"}], "returns": "string[]"},
      "compare": "unordered",
      "tests": [
          {"args": [["a", "b", "a", "c", "b", "a"], 2], "expected": ["a", "b"], "visible": True},
          {"args": [["x"], 1], "expected": ["x"], "visible": True},
          {"args": [["b", "a"], 1], "expected": ["a"]},
          {"args": [["go", "go", "rust", "rust", "py"], 2], "expected": ["go", "rust"]},
          {"args": [["q", "w", "e", "q"], 3], "expected": ["e", "q", "w"]},
      ],
      "hints": ["Count, then you need the k largest counts.", "A heap of size k is O(n log k)."],
      "expected_approach": "Count map + heap or sort; O(n log k) with a heap."}, top_k_frequent),
    ({"id": "product-except-self", "leetcode": {"number": 238, "slug": "product-of-array-except-self", "variant": False}, "title": "Product of the others", "tags": ["arrays", "prefix sums"],
      "statement": "Return a list where element i is the product of every element of `nums` except `nums[i]`. Don't use division.",
      "constraints": ["2 <= len(nums) <= 10^5", "Products fit in a 32-bit integer"],
      "signature": {"name": "product_except_self", "params": [{"name": "nums", "type": "int[]"}], "returns": "int[]"},
      "tests": [
          {"args": [[1, 2, 3, 4]], "expected": [24, 12, 8, 6], "visible": True},
          {"args": [[-1, 1, 0, -3, 3]], "expected": [0, 0, 9, 0, 0], "visible": True},
          {"args": [[2, 3]], "expected": [3, 2]},
          {"args": [[0, 0]], "expected": [0, 0]},
          {"args": [[5, 1, 1, 1]], "expected": [1, 5, 5, 5]},
      ],
      "hints": ["Product of everything to the left times everything to the right."],
      "expected_approach": "Prefix and suffix products; O(n) time, O(1) extra space."}, product_except_self),
    ({"id": "longest-unique-substring", "leetcode": {"number": 3, "slug": "longest-substring-without-repeating-characters", "variant": False}, "title": "Longest substring without repeats", "tags": ["sliding window", "strings"],
      "statement": "Return the length of the longest substring of `s` with no repeated characters.",
      "constraints": ["0 <= len(s) <= 5 * 10^4"],
      "signature": {"name": "longest_unique_substring", "params": [{"name": "s", "type": "string"}], "returns": "int"},
      "tests": [
          {"args": ["abcabcbb"], "expected": 3, "visible": True},
          {"args": ["bbbbb"], "expected": 1, "visible": True},
          {"args": ["pwwkew"], "expected": 3},
          {"args": [""], "expected": 0},
          {"args": ["abba"], "expected": 2},
          {"args": ["dvdf"], "expected": 3},
      ],
      "hints": ["Keep a window with no repeats and slide it."],
      "expected_approach": "Sliding window with last-seen indices; O(n)."}, longest_unique_substring),
    ({"id": "rate-limiter", "title": "Sliding-window rate limiter", "tags": ["queue", "sliding window", "systems"],
      "statement": "Requests arrive at the given `timestamps` (seconds, non-decreasing). Accept a request if fewer than `limit` requests were accepted in the last `window` seconds, i.e. accepted at times `t' > t - window`. Rejected requests don't count. Return whether each request is accepted.",
      "constraints": ["1 <= limit", "1 <= window", "0 <= len(timestamps) <= 10^5"],
      "signature": {"name": "rate_limit", "params": [{"name": "timestamps", "type": "int[]"}, {"name": "limit", "type": "int"}, {"name": "window", "type": "int"}], "returns": "bool[]"},
      "tests": [
          {"args": [[1, 1, 1, 2], 2, 10], "expected": [True, True, False, False], "visible": True},
          {"args": [[1, 2, 11, 12], 2, 10], "expected": [True, True, True, True], "visible": True, "explanation": "At t=11 the request from t=1 has left the window."},
          {"args": [[], 1, 1], "expected": []},
          {"args": [[0, 0, 5, 9, 10], 1, 5], "expected": [True, False, True, False, True]},
          {"args": [[3, 3, 3], 3, 1], "expected": [True, True, True]},
      ],
      "hints": ["Keep only accepted timestamps still inside the window.", "A deque lets you drop old ones from the front."],
      "expected_approach": "Deque of accepted timestamps; amortised O(1) per request."}, rate_limit),
    ({"id": "meeting-rooms", "leetcode": {"number": 253, "slug": "meeting-rooms-ii", "variant": False}, "title": "Minimum meeting rooms", "tags": ["intervals", "sorting", "heap"],
      "statement": "Each meeting is `[start, end)` (end is exclusive, so back-to-back meetings can share a room). Return the minimum number of rooms needed to hold all meetings.",
      "constraints": ["0 <= len(meetings) <= 10^4"],
      "signature": {"name": "min_meeting_rooms", "params": [{"name": "meetings", "type": "int[][]"}], "returns": "int"},
      "tests": [
          {"args": [[[0, 30], [5, 10], [15, 20]]], "expected": 2, "visible": True},
          {"args": [[[7, 10], [2, 4]]], "expected": 1, "visible": True},
          {"args": [[]], "expected": 0},
          {"args": [[[1, 5], [5, 10]]], "expected": 1},
          {"args": [[[1, 4], [2, 5], [3, 6]]], "expected": 3},
      ],
      "hints": ["Sort starts and ends separately, or use a min-heap of end times."],
      "expected_approach": "Sorted starts/ends sweep or min-heap; O(n log n)."}, min_meeting_rooms),
    ({"id": "count-islands", "leetcode": {"number": 200, "slug": "number-of-islands", "variant": False}, "title": "Count islands", "tags": ["graphs", "dfs", "bfs"],
      "statement": "`grid` is a 2D map of `\"1\"` (land) and `\"0\"` (water). An island is land connected horizontally or vertically. Return the number of islands.",
      "constraints": ["0 <= rows, cols <= 300"],
      "signature": {"name": "count_islands", "params": [{"name": "grid", "type": "string[][]"}], "returns": "int"},
      "tests": [
          {"args": [[["1", "1", "0"], ["0", "1", "0"], ["0", "0", "1"]]], "expected": 2, "visible": True},
          {"args": [[["0", "0"], ["0", "0"]]], "expected": 0, "visible": True},
          {"args": [[]], "expected": 0},
          {"args": [[["1", "0", "1", "0", "1"]]], "expected": 3},
          {"args": [[["1", "1"], ["1", "1"]]], "expected": 1},
      ],
      "hints": ["Flood-fill each island once you find unvisited land."],
      "expected_approach": "DFS/BFS flood fill; O(rows * cols)."}, count_islands),
    ({"id": "coin-change", "leetcode": {"number": 322, "slug": "coin-change", "variant": False}, "title": "Fewest coins", "tags": ["dynamic programming"],
      "statement": "Given coin denominations `coins` (unlimited supply of each) and an `amount`, return the fewest coins that add up to `amount`, or -1 if it can't be made.",
      "constraints": ["1 <= len(coins) <= 12", "0 <= amount <= 10^4"],
      "signature": {"name": "coin_change", "params": [{"name": "coins", "type": "int[]"}, {"name": "amount", "type": "int"}], "returns": "int"},
      "tests": [
          {"args": [[1, 2, 5], 11], "expected": 3, "visible": True, "explanation": "5 + 5 + 1"},
          {"args": [[2], 3], "expected": -1, "visible": True},
          {"args": [[1], 0], "expected": 0},
          {"args": [[3, 7], 14], "expected": 2},
          {"args": [[186, 419, 83, 408], 6249], "expected": 20},
      ],
      "hints": ["Greedy fails for some coin sets.", "Best answer for each amount from smaller amounts."],
      "expected_approach": "Bottom-up DP over amounts; O(amount * coins)."}, coin_change),
]  # fmt: skip
