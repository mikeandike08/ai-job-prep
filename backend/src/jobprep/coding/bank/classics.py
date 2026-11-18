# ruff: noqa: E501
"""More classic interview problems that correspond to popular LeetCode problems.

Statements are written in our own words; `leetcode` links to the original for reference.
"""


def binary_search(nums: list[int], target: int) -> int:
    lo, hi = 0, len(nums) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if nums[mid] == target:
            return mid
        if nums[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1


def contains_duplicate(nums: list[int]) -> bool:
    return len(set(nums)) != len(nums)


def is_palindrome(s: str) -> bool:
    chars = [c.lower() for c in s if c.isalnum()]
    return chars == chars[::-1]


def climb_stairs(n: int) -> int:
    a, b = 1, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def three_sum(nums: list[int]) -> list[list[int]]:
    nums = sorted(nums)
    out: list[list[int]] = []
    for i in range(len(nums) - 2):
        if i and nums[i] == nums[i - 1]:
            continue
        lo, hi = i + 1, len(nums) - 1
        while lo < hi:
            total = nums[i] + nums[lo] + nums[hi]
            if total < 0:
                lo += 1
            elif total > 0:
                hi -= 1
            else:
                out.append([nums[i], nums[lo], nums[hi]])
                lo += 1
                while lo < hi and nums[lo] == nums[lo - 1]:
                    lo += 1
                hi -= 1
    return out


def can_finish(num_courses: int, prerequisites: list[list[int]]) -> bool:
    from collections import deque

    indegree = [0] * num_courses
    graph: list[list[int]] = [[] for _ in range(num_courses)]
    for course, before in prerequisites:
        graph[before].append(course)
        indegree[course] += 1
    queue = deque(i for i in range(num_courses) if indegree[i] == 0)
    taken = 0
    while queue:
        c = queue.popleft()
        taken += 1
        for nxt in graph[c]:
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                queue.append(nxt)
    return taken == num_courses


def search_rotated(nums: list[int], target: int) -> int:
    lo, hi = 0, len(nums) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if nums[mid] == target:
            return mid
        if nums[lo] <= nums[mid]:
            if nums[lo] <= target < nums[mid]:
                hi = mid - 1
            else:
                lo = mid + 1
        elif nums[mid] < target <= nums[hi]:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1


def word_break(s: str, words: list[str]) -> bool:
    vocab = set(words)
    ok = [True] + [False] * len(s)
    for end in range(1, len(s) + 1):
        ok[end] = any(ok[start] and s[start:end] in vocab for start in range(end))
    return ok[len(s)]


def rob(nums: list[int]) -> int:
    take, skip = 0, 0
    for n in nums:
        take, skip = skip + n, max(take, skip)
    return max(take, skip)


def merge_k_sorted(lists: list[list[int]]) -> list[int]:
    import heapq

    heap = [(lst[0], i, 0) for i, lst in enumerate(lists) if lst]
    heapq.heapify(heap)
    out: list[int] = []
    while heap:
        value, i, j = heapq.heappop(heap)
        out.append(value)
        if j + 1 < len(lists[i]):
            heapq.heappush(heap, (lists[i][j + 1], i, j + 1))
    return out


def n_queens_count(n: int) -> int:
    def place(row: int, cols: int, diag: int, anti: int) -> int:
        if row == n:
            return 1
        count = 0
        for c in range(n):
            if cols >> c & 1 or diag >> (row + c) & 1 or anti >> (row - c + n) & 1:
                continue
            count += place(row + 1, cols | 1 << c, diag | 1 << (row + c), anti | 1 << (row - c + n))
        return count

    return place(0, 0, 0, 0)


def regex_match(s: str, p: str) -> bool:
    dp = [[False] * (len(p) + 1) for _ in range(len(s) + 1)]
    dp[len(s)][len(p)] = True
    for i in range(len(s), -1, -1):
        for j in range(len(p) - 1, -1, -1):
            first = i < len(s) and p[j] in (s[i], ".")
            if j + 1 < len(p) and p[j + 1] == "*":
                dp[i][j] = dp[i][j + 2] or (first and dp[i + 1][j])
            else:
                dp[i][j] = first and dp[i + 1][j + 1]
    return dp[0][0]


PROBLEMS = [
    ({"id": "binary-search", "difficulty": "easy", "leetcode": {"number": 704, "slug": "binary-search", "variant": False}, "title": "Binary search", "tags": ["binary search"],
      "statement": "`nums` is sorted in ascending order with distinct values. Return the index of `target`, or -1 if it isn't there. Aim for O(log n).",
      "constraints": ["0 <= len(nums) <= 10^4"],
      "signature": {"name": "binary_search", "params": [{"name": "nums", "type": "int[]"}, {"name": "target", "type": "int"}], "returns": "int"},
      "tests": [
          {"args": [[-1, 0, 3, 5, 9, 12], 9], "expected": 4, "visible": True},
          {"args": [[-1, 0, 3, 5, 9, 12], 2], "expected": -1, "visible": True},
          {"args": [[5], 5], "expected": 0},
          {"args": [[], 1], "expected": -1},
          {"args": [[1, 3], 3], "expected": 1},
      ],
      "hints": ["Halve the search range each step."],
      "expected_approach": "Iterative binary search; O(log n)."}, binary_search),
    ({"id": "contains-duplicate", "difficulty": "easy", "leetcode": {"number": 217, "slug": "contains-duplicate", "variant": False}, "title": "Contains duplicate", "tags": ["hash set"],
      "statement": "Return whether any value appears at least twice in `nums`.",
      "constraints": ["0 <= len(nums) <= 10^5"],
      "signature": {"name": "contains_duplicate", "params": [{"name": "nums", "type": "int[]"}], "returns": "bool"},
      "tests": [
          {"args": [[1, 2, 3, 1]], "expected": True, "visible": True},
          {"args": [[1, 2, 3, 4]], "expected": False, "visible": True},
          {"args": [[]], "expected": False},
          {"args": [[1, 1]], "expected": True},
          {"args": [[0, -1, -1]], "expected": True},
      ],
      "hints": ["Remember what you've seen."],
      "expected_approach": "Hash set; O(n) time, O(n) space."}, contains_duplicate),
    ({"id": "valid-palindrome", "difficulty": "easy", "leetcode": {"number": 125, "slug": "valid-palindrome", "variant": False}, "title": "Valid palindrome", "tags": ["two pointers", "strings"],
      "statement": "Ignoring case and every character that isn't a letter or digit, return whether `s` reads the same forwards and backwards.",
      "constraints": ["0 <= len(s) <= 2 * 10^5"],
      "signature": {"name": "is_palindrome", "params": [{"name": "s", "type": "string"}], "returns": "bool"},
      "tests": [
          {"args": ["A man, a plan, a canal: Panama"], "expected": True, "visible": True},
          {"args": ["race a car"], "expected": False, "visible": True},
          {"args": [" "], "expected": True},
          {"args": ["0P"], "expected": False},
          {"args": ["No 'x' in Nixon"], "expected": True},
      ],
      "hints": ["Two pointers moving inward, skipping other characters."],
      "expected_approach": "Two pointers; O(n) time, O(1) space."}, is_palindrome),
    ({"id": "climb-stairs", "difficulty": "easy", "leetcode": {"number": 70, "slug": "climbing-stairs", "variant": False}, "title": "Climbing stairs", "tags": ["dynamic programming"],
      "statement": "You climb a staircase of `n` steps, taking 1 or 2 steps at a time. In how many distinct ways can you reach the top?",
      "constraints": ["1 <= n <= 45"],
      "signature": {"name": "climb_stairs", "params": [{"name": "n", "type": "int"}], "returns": "int"},
      "tests": [
          {"args": [2], "expected": 2, "visible": True},
          {"args": [3], "expected": 3, "visible": True},
          {"args": [1], "expected": 1},
          {"args": [5], "expected": 8},
          {"args": [10], "expected": 89},
      ],
      "hints": ["Ways(n) depends on Ways(n-1) and Ways(n-2)."],
      "expected_approach": "Fibonacci-style DP with two variables; O(n) time, O(1) space."}, climb_stairs),
    ({"id": "three-sum", "difficulty": "medium", "leetcode": {"number": 15, "slug": "3sum", "variant": False}, "title": "Three numbers summing to zero", "tags": ["two pointers", "sorting"],
      "statement": "Return every distinct triplet of values from `nums` (using different positions) that sums to zero. Write each triplet in ascending order; the triplets themselves can be in any order. No duplicate triplets.",
      "constraints": ["0 <= len(nums) <= 3000"],
      "signature": {"name": "three_sum", "params": [{"name": "nums", "type": "int[]"}], "returns": "int[][]"},
      "compare": "unordered",
      "tests": [
          {"args": [[-1, 0, 1, 2, -1, -4]], "expected": [[-1, -1, 2], [-1, 0, 1]], "visible": True},
          {"args": [[0, 1, 1]], "expected": [], "visible": True},
          {"args": [[0, 0, 0]], "expected": [[0, 0, 0]]},
          {"args": [[]], "expected": []},
          {"args": [[-2, 0, 1, 1, 2]], "expected": [[-2, 0, 2], [-2, 1, 1]]},
      ],
      "hints": ["Sort first, then fix one number.", "Two pointers find the other two; skip duplicates."],
      "expected_approach": "Sort + two pointers; O(n^2) time."}, three_sum),
    ({"id": "course-schedule", "difficulty": "medium", "leetcode": {"number": 207, "slug": "course-schedule", "variant": False}, "title": "Can you finish all courses?", "tags": ["graphs", "topological sort"],
      "statement": "There are `num_courses` courses labelled 0 to num_courses - 1. Each pair `[a, b]` in `prerequisites` means you must take b before a. Return whether you can finish every course.",
      "constraints": ["1 <= num_courses <= 2000", "0 <= len(prerequisites) <= 5000"],
      "signature": {"name": "can_finish", "params": [{"name": "num_courses", "type": "int"}, {"name": "prerequisites", "type": "int[][]"}], "returns": "bool"},
      "tests": [
          {"args": [2, [[1, 0]]], "expected": True, "visible": True},
          {"args": [2, [[1, 0], [0, 1]]], "expected": False, "visible": True},
          {"args": [1, []], "expected": True},
          {"args": [3, [[1, 0], [2, 1]]], "expected": True},
          {"args": [3, [[0, 1], [1, 2], [2, 0]]], "expected": False},
      ],
      "hints": ["This is cycle detection in a directed graph.", "Kahn's algorithm: repeatedly take courses with no remaining prerequisites."],
      "expected_approach": "Topological sort (Kahn) or DFS colouring; O(V + E)."}, can_finish),
    ({"id": "search-rotated", "difficulty": "medium", "leetcode": {"number": 33, "slug": "search-in-rotated-sorted-array", "variant": False}, "title": "Search a rotated sorted list", "tags": ["binary search"],
      "statement": "A sorted list of distinct integers was rotated at an unknown point (e.g. [0,1,2,4,5,6,7] became [4,5,6,7,0,1,2]). Return the index of `target`, or -1. Aim for O(log n).",
      "constraints": ["1 <= len(nums) <= 5000"],
      "signature": {"name": "search_rotated", "params": [{"name": "nums", "type": "int[]"}, {"name": "target", "type": "int"}], "returns": "int"},
      "tests": [
          {"args": [[4, 5, 6, 7, 0, 1, 2], 0], "expected": 4, "visible": True},
          {"args": [[4, 5, 6, 7, 0, 1, 2], 3], "expected": -1, "visible": True},
          {"args": [[1], 0], "expected": -1},
          {"args": [[1], 1], "expected": 0},
          {"args": [[3, 1], 1], "expected": 1},
          {"args": [[5, 1, 3], 5], "expected": 0},
      ],
      "hints": ["One half of the range is always sorted.", "Decide which half could contain the target."],
      "expected_approach": "Modified binary search; O(log n)."}, search_rotated),
    ({"id": "word-break", "difficulty": "medium", "leetcode": {"number": 139, "slug": "word-break", "variant": False}, "title": "Word break", "tags": ["dynamic programming", "strings"],
      "statement": "Return whether `s` can be split into a sequence of one or more words from `words` (words can be reused).",
      "constraints": ["0 <= len(s) <= 300", "1 <= len(words) <= 1000"],
      "signature": {"name": "word_break", "params": [{"name": "s", "type": "string"}, {"name": "words", "type": "string[]"}], "returns": "bool"},
      "tests": [
          {"args": ["leetcode", ["leet", "code"]], "expected": True, "visible": True},
          {"args": ["catsandog", ["cats", "dog", "sand", "and", "cat"]], "expected": False, "visible": True},
          {"args": ["applepenapple", ["apple", "pen"]], "expected": True},
          {"args": ["", ["a"]], "expected": True},
          {"args": ["aaaaaaa", ["aaaa", "aaa"]], "expected": True},
      ],
      "hints": ["Can the prefix ending at i be built?"],
      "expected_approach": "DP over prefixes; O(n^2) substring checks."}, word_break),
    ({"id": "house-robber", "difficulty": "medium", "leetcode": {"number": 198, "slug": "house-robber", "variant": False}, "title": "Non-adjacent maximum sum", "tags": ["dynamic programming"],
      "statement": "`nums[i]` is the value of house i on a street. You can't take from two adjacent houses. Return the largest total you can take.",
      "constraints": ["0 <= len(nums) <= 100", "0 <= nums[i] <= 400"],
      "signature": {"name": "rob", "params": [{"name": "nums", "type": "int[]"}], "returns": "int"},
      "tests": [
          {"args": [[1, 2, 3, 1]], "expected": 4, "visible": True},
          {"args": [[2, 7, 9, 3, 1]], "expected": 12, "visible": True},
          {"args": [[]], "expected": 0},
          {"args": [[5]], "expected": 5},
          {"args": [[2, 1, 1, 2]], "expected": 4},
      ],
      "hints": ["For each house: take it (plus best two back) or skip it."],
      "expected_approach": "DP with two running values; O(n) time, O(1) space."}, rob),
    ({"id": "merge-k-sorted", "difficulty": "hard", "leetcode": {"number": 23, "slug": "merge-k-sorted-lists", "variant": True}, "title": "Merge k sorted lists", "tags": ["heap", "divide and conquer"],
      "statement": "`lists` holds k lists, each sorted ascending. Return one ascending list with all their values. Aim for better than merging them one by one.",
      "constraints": ["0 <= k <= 10^4", "total length <= 10^4"],
      "signature": {"name": "merge_k_sorted", "params": [{"name": "lists", "type": "int[][]"}], "returns": "int[]"},
      "tests": [
          {"args": [[[1, 4, 5], [1, 3, 4], [2, 6]]], "expected": [1, 1, 2, 3, 4, 4, 5, 6], "visible": True},
          {"args": [[]], "expected": [], "visible": True},
          {"args": [[[]]], "expected": []},
          {"args": [[[1], [0]]], "expected": [0, 1]},
          {"args": [[[-1, 5], [], [2]]], "expected": [-1, 2, 5]},
      ],
      "hints": ["Always take the smallest current head.", "A min-heap of heads gives O(N log k)."],
      "expected_approach": "Min-heap of list heads (or pairwise merging); O(N log k)."}, merge_k_sorted),
    ({"id": "n-queens-count", "difficulty": "hard", "leetcode": {"number": 52, "slug": "n-queens-ii", "variant": False}, "title": "Count N-queens placements", "tags": ["backtracking"],
      "statement": "Return how many ways you can place `n` queens on an n×n chessboard so that no two attack each other (same row, column or diagonal).",
      "constraints": ["1 <= n <= 9"],
      "signature": {"name": "n_queens_count", "params": [{"name": "n", "type": "int"}], "returns": "int"},
      "tests": [
          {"args": [4], "expected": 2, "visible": True},
          {"args": [1], "expected": 1, "visible": True},
          {"args": [2], "expected": 0},
          {"args": [3], "expected": 0},
          {"args": [6], "expected": 4},
          {"args": [8], "expected": 92},
      ],
      "hints": ["Place one queen per row.", "Track used columns and both diagonals."],
      "expected_approach": "Backtracking with column/diagonal sets (or bitmasks); exponential but heavily pruned."}, n_queens_count),
    ({"id": "regex-match", "difficulty": "hard", "leetcode": {"number": 10, "slug": "regular-expression-matching", "variant": False}, "title": "Pattern matching with . and *", "tags": ["dynamic programming", "recursion"],
      "statement": "Return whether pattern `p` matches the whole string `s`. In the pattern, `.` matches any single character and `x*` matches zero or more of the preceding element x. Every `*` follows a valid character.",
      "constraints": ["0 <= len(s) <= 20", "0 <= len(p) <= 20"],
      "signature": {"name": "regex_match", "params": [{"name": "s", "type": "string"}, {"name": "p", "type": "string"}], "returns": "bool"},
      "tests": [
          {"args": ["aa", "a"], "expected": False, "visible": True},
          {"args": ["aa", "a*"], "expected": True, "visible": True},
          {"args": ["ab", ".*"], "expected": True},
          {"args": ["aab", "c*a*b"], "expected": True},
          {"args": ["mississippi", "mis*is*p*."], "expected": False},
          {"args": ["", ""], "expected": True},
          {"args": ["", "a*"], "expected": True},
      ],
      "hints": ["Match from the end, or define dp[i][j] over suffixes.", "A star either uses zero copies or consumes one character."],
      "expected_approach": "DP over (i, j); O(len(s) * len(p))."}, regex_match),
]  # fmt: skip
