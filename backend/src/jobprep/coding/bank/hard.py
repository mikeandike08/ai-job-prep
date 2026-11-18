# ruff: noqa: E501
"""Hard bank problems."""


def trap_rain_water(heights: list[int]) -> int:
    left, right = 0, len(heights) - 1
    left_max = right_max = water = 0
    while left < right:
        if heights[left] < heights[right]:
            left_max = max(left_max, heights[left])
            water += left_max - heights[left]
            left += 1
        else:
            right_max = max(right_max, heights[right])
            water += right_max - heights[right]
            right -= 1
    return water


def median_sorted_arrays(a: list[int], b: list[int]) -> float:
    if len(a) > len(b):
        a, b = b, a
    m, n = len(a), len(b)
    lo, hi, half = 0, m, (m + n + 1) // 2
    while True:
        i = (lo + hi) // 2
        j = half - i
        a_left = a[i - 1] if i > 0 else float("-inf")
        a_right = a[i] if i < m else float("inf")
        b_left = b[j - 1] if j > 0 else float("-inf")
        b_right = b[j] if j < n else float("inf")
        if a_left <= b_right and b_left <= a_right:
            if (m + n) % 2:
                return float(max(a_left, b_left))
            return (max(a_left, b_left) + min(a_right, b_right)) / 2
        if a_left > b_right:
            hi = i - 1
        else:
            lo = i + 1


def edit_distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            if a[i - 1] == b[j - 1]:
                cur[j] = prev[j - 1]
            else:
                cur[j] = 1 + min(prev[j], cur[j - 1], prev[j - 1])
        prev = cur
    return prev[-1]


def longest_valid_parens(s: str) -> int:
    stack = [-1]
    best = 0
    for i, ch in enumerate(s):
        if ch == "(":
            stack.append(i)
        else:
            stack.pop()
            if not stack:
                stack.append(i)
            else:
                best = max(best, i - stack[-1])
    return best


def sliding_window_max(nums: list[int], k: int) -> list[int]:
    from collections import deque

    dq: deque[int] = deque()
    out: list[int] = []
    for i, n in enumerate(nums):
        while dq and nums[dq[-1]] <= n:
            dq.pop()
        dq.append(i)
        if dq[0] <= i - k:
            dq.popleft()
        if i >= k - 1:
            out.append(nums[dq[0]])
    return out


def min_window(s: str, t: str) -> str:
    if not t:
        return ""
    need: dict[str, int] = {}
    for ch in t:
        need[ch] = need.get(ch, 0) + 1
    missing = len(t)
    start = best_start = 0
    best_len = float("inf")
    for end, ch in enumerate(s):
        if need.get(ch, 0) > 0:
            missing -= 1
        need[ch] = need.get(ch, 0) - 1
        while missing == 0:
            if end - start + 1 < best_len:
                best_start, best_len = start, end - start + 1
            need[s[start]] += 1
            if need[s[start]] > 0:
                missing += 1
            start += 1
    return "" if best_len == float("inf") else s[best_start : best_start + int(best_len)]


def lru_cache_ops(capacity: int, ops: list[str], keys: list[int], values: list[int]) -> list[int]:
    from collections import OrderedDict

    cache: OrderedDict[int, int] = OrderedDict()
    out: list[int] = []
    for op, key, value in zip(ops, keys, values, strict=True):
        if op == "get":
            if key in cache:
                cache.move_to_end(key)
                out.append(cache[key])
            else:
                out.append(-1)
        else:
            if key in cache:
                cache.move_to_end(key)
            cache[key] = value
            if len(cache) > capacity:
                cache.popitem(last=False)
    return out


def largest_rectangle(heights: list[int]) -> int:
    stack: list[int] = []
    best = 0
    for i, h in enumerate(heights + [0]):
        while stack and heights[stack[-1]] >= h:
            height = heights[stack.pop()]
            width = i if not stack else i - stack[-1] - 1
            best = max(best, height * width)
        stack.append(i)
    return best


PROBLEMS = [
    ({"id": "trap-rain-water", "leetcode": {"number": 42, "slug": "trapping-rain-water", "variant": False}, "title": "Trapped rain water", "tags": ["two pointers", "arrays"],
      "statement": "`heights` describes an elevation map where each bar has width 1. Return how much water is trapped after it rains.",
      "constraints": ["0 <= len(heights) <= 2 * 10^4", "0 <= heights[i] <= 10^5"],
      "signature": {"name": "trap_rain_water", "params": [{"name": "heights", "type": "int[]"}], "returns": "int"},
      "tests": [
          {"args": [[0, 1, 0, 2, 1, 0, 1, 3, 2, 1, 2, 1]], "expected": 6, "visible": True},
          {"args": [[4, 2, 0, 3, 2, 5]], "expected": 9, "visible": True},
          {"args": [[]], "expected": 0},
          {"args": [[3, 2, 1]], "expected": 0},
          {"args": [[2, 0, 2]], "expected": 2},
      ],
      "hints": ["Water above a bar depends on the tallest bar on each side.", "Two pointers avoid storing both max arrays."],
      "expected_approach": "Two pointers with running maxima; O(n) time, O(1) space."}, trap_rain_water),
    ({"id": "median-sorted", "leetcode": {"number": 4, "slug": "median-of-two-sorted-arrays", "variant": False}, "title": "Median of two sorted lists", "tags": ["binary search"],
      "statement": "Given two sorted lists `a` and `b` (not both empty), return the median of all their elements. Aim for better than linear time.",
      "constraints": ["0 <= len(a), len(b) <= 1000", "1 <= len(a) + len(b)"],
      "signature": {"name": "median_sorted_arrays", "params": [{"name": "a", "type": "int[]"}, {"name": "b", "type": "int[]"}], "returns": "float"},
      "compare": "float",
      "tests": [
          {"args": [[1, 3], [2]], "expected": 2.0, "visible": True},
          {"args": [[1, 2], [3, 4]], "expected": 2.5, "visible": True},
          {"args": [[], [1]], "expected": 1.0},
          {"args": [[0, 0], [0, 0]], "expected": 0.0},
          {"args": [[1, 5, 9], [2, 3, 4, 10]], "expected": 4.0},
      ],
      "hints": ["Partition both lists so the left halves together hold half the elements.", "Binary search the partition in the shorter list."],
      "expected_approach": "Binary search on partition; O(log min(m, n))."}, median_sorted_arrays),
    ({"id": "edit-distance", "leetcode": {"number": 72, "slug": "edit-distance", "variant": False}, "title": "Edit distance", "tags": ["dynamic programming", "strings"],
      "statement": "Return the minimum number of single-character insertions, deletions or substitutions to turn `a` into `b`.",
      "constraints": ["0 <= len(a), len(b) <= 500"],
      "signature": {"name": "edit_distance", "params": [{"name": "a", "type": "string"}, {"name": "b", "type": "string"}], "returns": "int"},
      "tests": [
          {"args": ["horse", "ros"], "expected": 3, "visible": True},
          {"args": ["intention", "execution"], "expected": 5, "visible": True},
          {"args": ["", "abc"], "expected": 3},
          {"args": ["same", "same"], "expected": 0},
          {"args": ["kitten", "sitting"], "expected": 3},
      ],
      "hints": ["Define the answer for prefixes a[:i], b[:j]."],
      "expected_approach": "2D DP (or two rows); O(m * n) time."}, edit_distance),
    ({"id": "longest-valid-parens", "leetcode": {"number": 32, "slug": "longest-valid-parentheses", "variant": False}, "title": "Longest valid parentheses", "tags": ["stack", "dynamic programming"],
      "statement": "Given a string of `(` and `)`, return the length of the longest contiguous substring that is a valid parentheses sequence.",
      "constraints": ["0 <= len(s) <= 3 * 10^4"],
      "signature": {"name": "longest_valid_parens", "params": [{"name": "s", "type": "string"}], "returns": "int"},
      "tests": [
          {"args": ["(()"], "expected": 2, "visible": True},
          {"args": [")()())"], "expected": 4, "visible": True},
          {"args": [""], "expected": 0},
          {"args": ["()(())"], "expected": 6},
          {"args": ["())(()"], "expected": 2},
      ],
      "hints": ["A stack of indices, seeded with a sentinel, marks where valid runs start."],
      "expected_approach": "Index stack with sentinel; O(n)."}, longest_valid_parens),
    ({"id": "sliding-window-max", "leetcode": {"number": 239, "slug": "sliding-window-maximum", "variant": False}, "title": "Sliding window maximum", "tags": ["deque", "sliding window"],
      "statement": "Return the maximum of each window of size `k` as it slides from left to right across `nums`.",
      "constraints": ["1 <= k <= len(nums) <= 10^5"],
      "signature": {"name": "sliding_window_max", "params": [{"name": "nums", "type": "int[]"}, {"name": "k", "type": "int"}], "returns": "int[]"},
      "tests": [
          {"args": [[1, 3, -1, -3, 5, 3, 6, 7], 3], "expected": [3, 3, 5, 5, 6, 7], "visible": True},
          {"args": [[1], 1], "expected": [1], "visible": True},
          {"args": [[9, 8, 7, 6], 2], "expected": [9, 8, 7]},
          {"args": [[1, 2, 3, 4], 4], "expected": [4]},
          {"args": [[4, 4, 4], 2], "expected": [4, 4]},
      ],
      "hints": ["Keep candidate indices in decreasing value order."],
      "expected_approach": "Monotonic deque; O(n)."}, sliding_window_max),
    ({"id": "min-window", "leetcode": {"number": 76, "slug": "minimum-window-substring", "variant": False}, "title": "Minimum window containing all characters", "tags": ["sliding window", "hash map"],
      "statement": "Return the shortest substring of `s` that contains every character of `t` (including duplicates). Return \"\" if none exists. If several have the same length, return the leftmost.",
      "constraints": ["0 <= len(s), len(t) <= 10^5"],
      "signature": {"name": "min_window", "params": [{"name": "s", "type": "string"}, {"name": "t", "type": "string"}], "returns": "string"},
      "tests": [
          {"args": ["ADOBECODEBANC", "ABC"], "expected": "BANC", "visible": True},
          {"args": ["a", "aa"], "expected": "", "visible": True},
          {"args": ["a", "a"], "expected": "a"},
          {"args": ["aaflslflsldkalskaaa", "aaa"], "expected": "aaa"},
          {"args": ["abc", ""], "expected": ""},
      ],
      "hints": ["Grow the window until it's valid, then shrink from the left."],
      "expected_approach": "Sliding window with a need-count map; O(len(s) + len(t))."}, min_window),
    ({"id": "lru-cache", "leetcode": {"number": 146, "slug": "lru-cache", "variant": True}, "title": "LRU cache", "tags": ["design", "linked list", "hash map"],
      "statement": "Simulate an LRU cache with the given `capacity`. Operation i is `ops[i]` (`\"put\"` or `\"get\"`) on `keys[i]` (and `values[i]` for put; ignored for get). `get` returns the value or -1 and marks the key as recently used. `put` inserts or updates and evicts the least recently used key when over capacity. Return the results of the `get` operations in order.",
      "constraints": ["1 <= capacity <= 3000", "Aim for O(1) per operation"],
      "signature": {"name": "lru_cache_ops", "params": [{"name": "capacity", "type": "int"}, {"name": "ops", "type": "string[]"}, {"name": "keys", "type": "int[]"}, {"name": "values", "type": "int[]"}], "returns": "int[]"},
      "tests": [
          {"args": [2, ["put", "put", "get", "put", "get", "put", "get", "get", "get"], [1, 2, 1, 3, 2, 4, 1, 3, 4], [1, 2, 0, 3, 0, 4, 0, 0, 0]], "expected": [1, -1, -1, 3, 4], "visible": True},
          {"args": [1, ["get"], [5], [0]], "expected": [-1], "visible": True},
          {"args": [1, ["put", "put", "get", "get"], [1, 1, 1, 2], [10, 20, 0, 0]], "expected": [20, -1]},
          {"args": [2, ["put", "put", "get", "put", "get", "get"], [1, 2, 1, 3, 2, 1], [1, 2, 0, 3, 0, 0]], "expected": [1, -1, 1]},
          {"args": [3, [], [], []], "expected": []},
      ],
      "hints": ["You need O(1) lookup and O(1) 'move to most recent'.", "Hash map + doubly linked list (or an ordered dict)."],
      "expected_approach": "Hash map + doubly linked list; O(1) per op."}, lru_cache_ops),
    ({"id": "largest-rectangle", "leetcode": {"number": 84, "slug": "largest-rectangle-in-histogram", "variant": False}, "title": "Largest rectangle in a histogram", "tags": ["stack"],
      "statement": "`heights` are bar heights in a histogram where each bar has width 1. Return the area of the largest rectangle that fits inside the histogram.",
      "constraints": ["0 <= len(heights) <= 10^5"],
      "signature": {"name": "largest_rectangle", "params": [{"name": "heights", "type": "int[]"}], "returns": "int"},
      "tests": [
          {"args": [[2, 1, 5, 6, 2, 3]], "expected": 10, "visible": True},
          {"args": [[2, 4]], "expected": 4, "visible": True},
          {"args": [[]], "expected": 0},
          {"args": [[3, 3, 3]], "expected": 9},
          {"args": [[6, 2, 5, 4, 5, 1, 6]], "expected": 12},
      ],
      "hints": ["For each bar, how far can it extend left and right?", "A monotonic stack finds both in one pass."],
      "expected_approach": "Monotonic increasing stack; O(n)."}, largest_rectangle),
]  # fmt: skip
