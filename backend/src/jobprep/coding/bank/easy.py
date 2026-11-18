# ruff: noqa: E501
"""Easy bank problems."""


def two_sum(nums: list[int], target: int) -> list[int]:
    seen: dict[int, int] = {}
    for i, n in enumerate(nums):
        if target - n in seen:
            return [seen[target - n], i]
        seen[n] = i
    return []


def is_valid_brackets(s: str) -> bool:
    pairs = {")": "(", "]": "[", "}": "{"}
    stack: list[str] = []
    for ch in s:
        if ch in "([{":
            stack.append(ch)
        elif ch in pairs and (not stack or stack.pop() != pairs[ch]):
            return False
    return not stack


def merge_sorted(a: list[int], b: list[int]) -> list[int]:
    i = j = 0
    out: list[int] = []
    while i < len(a) and j < len(b):
        if a[i] <= b[j]:
            out.append(a[i])
            i += 1
        else:
            out.append(b[j])
            j += 1
    return out + a[i:] + b[j:]


def max_profit(prices: list[int]) -> int:
    best, low = 0, float("inf")
    for p in prices:
        low = min(low, p)
        best = max(best, p - low)
    return int(best)


def first_unique_char(s: str) -> int:
    counts: dict[str, int] = {}
    for ch in s:
        counts[ch] = counts.get(ch, 0) + 1
    for i, ch in enumerate(s):
        if counts[ch] == 1:
            return i
    return -1


def is_anagram(a: str, b: str) -> bool:
    return sorted(a) == sorted(b)


def count_status_codes(lines: list[str]) -> list[int]:
    counts = [0, 0, 0]
    for line in lines:
        parts = line.split()
        if len(parts) < 2 or not parts[1].isdigit():
            continue
        code = int(parts[1])
        if 200 <= code < 300:
            counts[0] += 1
        elif 400 <= code < 500:
            counts[1] += 1
        elif 500 <= code < 600:
            counts[2] += 1
    return counts


def longest_common_prefix(words: list[str]) -> str:
    if not words:
        return ""
    prefix = words[0]
    for w in words[1:]:
        while not w.startswith(prefix):
            prefix = prefix[:-1]
    return prefix


PROBLEMS = [
    ({"id": "two-sum", "leetcode": {"number": 1, "slug": "two-sum", "variant": False}, "title": "Two sum", "tags": ["hash map", "arrays"],
      "statement": "Given a list of integers `nums` and an integer `target`, return the indices of the two numbers that add up to `target`, smaller index first. Exactly one valid pair exists, and you can't use the same element twice.",
      "constraints": ["2 <= len(nums) <= 10^4", "Exactly one answer exists"],
      "signature": {"name": "two_sum", "params": [{"name": "nums", "type": "int[]"}, {"name": "target", "type": "int"}], "returns": "int[]"},
      "tests": [
          {"args": [[2, 7, 11, 15], 9], "expected": [0, 1], "visible": True, "explanation": "nums[0] + nums[1] = 9"},
          {"args": [[3, 2, 4], 6], "expected": [1, 2], "visible": True},
          {"args": [[3, 3], 6], "expected": [0, 1]},
          {"args": [[-1, -2, -3, -4, -5], -8], "expected": [2, 4]},
          {"args": [[0, 4, 3, 0], 0], "expected": [0, 3]},
          {"args": [[1, 5, 9, 14, 20], 34], "expected": [3, 4]},
      ],
      "hints": ["What do you need to have seen before to finish a pair at index i?", "A hash map from value to index gives O(n)."],
      "expected_approach": "One pass with a hash map of value -> index: O(n) time, O(n) space."}, two_sum),
    ({"id": "valid-brackets", "leetcode": {"number": 20, "slug": "valid-parentheses", "variant": True}, "title": "Valid brackets", "tags": ["stack", "strings"],
      "statement": "Given a string containing the characters `()[]{}` and possibly other characters, return whether every bracket is closed by the same type of bracket in the correct order. Other characters are ignored.",
      "constraints": ["0 <= len(s) <= 10^4"],
      "signature": {"name": "is_valid_brackets", "params": [{"name": "s", "type": "string"}], "returns": "bool"},
      "tests": [
          {"args": ["()[]{}"], "expected": True, "visible": True},
          {"args": ["(]"], "expected": False, "visible": True},
          {"args": ["{[()]}"], "expected": True},
          {"args": ["([)]"], "expected": False},
          {"args": [""], "expected": True},
          {"args": ["f(x[0]) {return y}"], "expected": True},
          {"args": ["(("], "expected": False},
      ],
      "hints": ["Which bracket must close next?", "A stack holds the open brackets."],
      "expected_approach": "Stack of open brackets; O(n) time, O(n) space."}, is_valid_brackets),
    ({"id": "merge-sorted", "leetcode": {"number": 88, "slug": "merge-sorted-array", "variant": True}, "title": "Merge two sorted lists", "tags": ["two pointers"],
      "statement": "Given two lists of integers each sorted in non-decreasing order, return one sorted list containing all elements of both.",
      "constraints": ["0 <= len(a), len(b) <= 10^5"],
      "signature": {"name": "merge_sorted", "params": [{"name": "a", "type": "int[]"}, {"name": "b", "type": "int[]"}], "returns": "int[]"},
      "tests": [
          {"args": [[1, 3, 5], [2, 4, 6]], "expected": [1, 2, 3, 4, 5, 6], "visible": True},
          {"args": [[], [1]], "expected": [1], "visible": True},
          {"args": [[1, 1, 2], [1, 3]], "expected": [1, 1, 1, 2, 3]},
          {"args": [[], []], "expected": []},
          {"args": [[-5, 0], [-10, 10]], "expected": [-10, -5, 0, 10]},
      ],
      "hints": ["Compare the fronts of both lists."],
      "expected_approach": "Two pointers; O(n + m) time."}, merge_sorted),
    ({"id": "max-profit", "leetcode": {"number": 121, "slug": "best-time-to-buy-and-sell-stock", "variant": False}, "title": "Best time to sell", "tags": ["arrays", "greedy"],
      "statement": "`prices[i]` is a stock's price on day i. Choose one day to buy and a later day to sell. Return the maximum profit, or 0 if no profit is possible.",
      "constraints": ["1 <= len(prices) <= 10^5", "0 <= prices[i] <= 10^4"],
      "signature": {"name": "max_profit", "params": [{"name": "prices", "type": "int[]"}], "returns": "int"},
      "tests": [
          {"args": [[7, 1, 5, 3, 6, 4]], "expected": 5, "visible": True, "explanation": "Buy at 1, sell at 6."},
          {"args": [[7, 6, 4, 3, 1]], "expected": 0, "visible": True},
          {"args": [[1]], "expected": 0},
          {"args": [[2, 4, 1, 7]], "expected": 6},
          {"args": [[3, 3, 3]], "expected": 0},
      ],
      "hints": ["Track the lowest price seen so far."],
      "expected_approach": "Single pass tracking the minimum; O(n) time, O(1) space."}, max_profit),
    ({"id": "first-unique-char", "leetcode": {"number": 387, "slug": "first-unique-character-in-a-string", "variant": False}, "title": "First unique character", "tags": ["hash map", "strings"],
      "statement": "Return the index of the first character in `s` that appears exactly once, or -1 if there is none.",
      "constraints": ["0 <= len(s) <= 10^5"],
      "signature": {"name": "first_unique_char", "params": [{"name": "s", "type": "string"}], "returns": "int"},
      "tests": [
          {"args": ["leetcode"], "expected": 0, "visible": True},
          {"args": ["loveleetcode"], "expected": 2, "visible": True},
          {"args": ["aabb"], "expected": -1},
          {"args": [""], "expected": -1},
          {"args": ["abcabd"], "expected": 2},
      ],
      "hints": ["Count first, then scan."],
      "expected_approach": "Two passes with a count map; O(n) time."}, first_unique_char),
    ({"id": "is-anagram", "leetcode": {"number": 242, "slug": "valid-anagram", "variant": False}, "title": "Anagram check", "tags": ["strings", "sorting"],
      "statement": "Return whether `b` is an anagram of `a`: the same characters with the same counts, in any order.",
      "constraints": ["0 <= len(a), len(b) <= 10^5"],
      "signature": {"name": "is_anagram", "params": [{"name": "a", "type": "string"}, {"name": "b", "type": "string"}], "returns": "bool"},
      "tests": [
          {"args": ["listen", "silent"], "expected": True, "visible": True},
          {"args": ["rat", "car"], "expected": False, "visible": True},
          {"args": ["", ""], "expected": True},
          {"args": ["aab", "abb"], "expected": False},
          {"args": ["ab", "abc"], "expected": False},
      ],
      "hints": ["Compare character counts."],
      "expected_approach": "Count map O(n), or sort O(n log n)."}, is_anagram),
    ({"id": "status-codes", "title": "Count HTTP status codes", "tags": ["parsing", "strings"],
      "statement": "Each log line looks like `\"<path> <status>\"`, e.g. `\"/api/users 200\"`. Return `[successes, client_errors, server_errors]`: how many lines have a 2xx, 4xx and 5xx status. Ignore lines that are malformed or have other statuses.",
      "constraints": ["0 <= len(lines) <= 10^5"],
      "signature": {"name": "count_status_codes", "params": [{"name": "lines", "type": "string[]"}], "returns": "int[]"},
      "tests": [
          {"args": [["/a 200", "/b 404", "/c 500", "/d 201"]], "expected": [2, 1, 1], "visible": True},
          {"args": [["/a 301", "garbage", "/b"]], "expected": [0, 0, 0], "visible": True},
          {"args": [[]], "expected": [0, 0, 0]},
          {"args": [["/x 503", "/y 503", "/z 499"]], "expected": [0, 1, 2]},
          {"args": [["/a 2OO", "/b 200"]], "expected": [1, 0, 0]},
      ],
      "hints": ["Split each line and check the second field is numeric."],
      "expected_approach": "One pass with defensive parsing; O(total length)."}, count_status_codes),
    ({"id": "common-prefix", "leetcode": {"number": 14, "slug": "longest-common-prefix", "variant": False}, "title": "Longest common prefix", "tags": ["strings"],
      "statement": "Return the longest string that is a prefix of every word in `words` (empty string if none).",
      "constraints": ["0 <= len(words) <= 200"],
      "signature": {"name": "longest_common_prefix", "params": [{"name": "words", "type": "string[]"}], "returns": "string"},
      "tests": [
          {"args": [["flower", "flow", "flight"]], "expected": "fl", "visible": True},
          {"args": [["dog", "racecar", "car"]], "expected": "", "visible": True},
          {"args": [[]], "expected": ""},
          {"args": [["alone"]], "expected": "alone"},
          {"args": [["ab", "a"]], "expected": "a"},
      ],
      "hints": ["Shrink a candidate prefix."],
      "expected_approach": "Shrink the first word as a prefix, or compare column by column; O(total chars)."}, longest_common_prefix),
]  # fmt: skip
