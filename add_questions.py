"""Adds 22 questions (24 in total with the 2 samples).  Run once:  python add_questions.py"""
from app import app
from code_runner import grade_submission
from models import Question, db

# topic, difficulty, task, signature, solution body, "call == expected" tests, hint question
Q = [
 ("loops",1,"Return the sum of the whole numbers from 1 to n.","sum_to(n)","return sum(range(1, n + 1))",["sum_to(1) == 1","sum_to(4) == 10","sum_to(0) == 0"],"Which numbers does range give you?"),
 ("loops",1,"Return how many numbers in the list are even.","count_even(nums)","return sum(1 for x in nums if x % 2 == 0)",["count_even([1,2,3,4]) == 2","count_even([]) == 0","count_even([1,3]) == 0"],"How do you test if a number is even?"),
 ("loops",2,"Return the factorial of n (n is 0 or more).","factorial(n)","r = 1\n    for i in range(2, n + 1):\n        r *= i\n    return r",["factorial(0) == 1","factorial(1) == 1","factorial(5) == 120"],"What should the result start as?"),
 ("loops",3,"Return a list for 1 to n: 'Fizz' for multiples of 3, 'Buzz' for 5, 'FizzBuzz' for both, otherwise the number.","fizzbuzz(n)","return ['Fizz' * (i % 3 == 0) + 'Buzz' * (i % 5 == 0) or i for i in range(1, n + 1)]",["fizzbuzz(3) == [1,2,'Fizz']","fizzbuzz(5)[-1] == 'Buzz'","fizzbuzz(15)[-1] == 'FizzBuzz'"],"Which condition must be checked first?"),
 ("loops",3,"Return True if n is a prime number.","is_prime(n)","return n > 1 and all(n % d for d in range(2, int(n ** 0.5) + 1))",["is_prime(2) == True","is_prime(9) == False","is_prime(1) == False"],"Which numbers could divide n?"),
 ("loops",4,"Return the first n Fibonacci numbers, starting 0, 1.","fib(n)","a, b, out = 0, 1, []\n    for _ in range(n):\n        out.append(a)\n        a, b = b, a + b\n    return out",["fib(0) == []","fib(1) == [0]","fib(6) == [0,1,1,2,3,5]"],"Which two values must you remember?"),
 ("loops",5,"Return how many Collatz steps it takes n to reach 1 (even: halve, odd: 3n+1).","collatz_steps(n)","s = 0\n    while n != 1:\n        n = n // 2 if n % 2 == 0 else 3 * n + 1\n        s += 1\n    return s",["collatz_steps(1) == 0","collatz_steps(6) == 8","collatz_steps(7) == 16"],"When should the loop stop?"),
 ("strings",1,"Return the number of vowels in a string.","count_vowels(s)","return sum(c in 'aeiou' for c in s.lower())",["count_vowels('hello') == 2","count_vowels('AEI') == 3","count_vowels('') == 0"],"How do you handle capital letters?"),
 ("strings",1,"Return the string in capitals with '!' at the end.","shout(s)","return s.upper() + '!'",["shout('hi') == 'HI!'","shout('') == '!'","shout('Ab') == 'AB!'"],"Which string method makes capitals?"),
 ("strings",2,"Return True if the string is a palindrome, ignoring case and spaces.","is_palindrome(s)","t = s.lower().replace(' ', '')\n    return t == t[::-1]",["is_palindrome('Never odd or even') == True","is_palindrome('abc') == False","is_palindrome('') == True"],"How can you clean the text first?"),
 ("strings",3,"Return a dictionary counting each word, ignoring case.","word_count(s)","d = {}\n    for w in s.lower().split():\n        d[w] = d.get(w, 0) + 1\n    return d",["word_count('a b A') == {'a': 2, 'b': 1}","word_count('') == {}","word_count('hi') == {'hi': 1}"],"What does split() return?"),
 ("strings",3,"Return the first character that appears only once, or '' if none.","first_unique(s)","return next((c for c in s if s.count(c) == 1), '')",["first_unique('aabc') == 'b'","first_unique('aa') == ''","first_unique('z') == 'z'"],"How do you count one character?"),
 ("strings",4,"Compress repeated characters: 'aaab' becomes 'a3b1'.","compress(s)","out, i = '', 0\n    while i < len(s):\n        j = i\n        while j < len(s) and s[j] == s[i]:\n            j += 1\n        out += s[i] + str(j - i)\n        i = j\n    return out",["compress('aaab') == 'a3b1'","compress('') == ''","compress('aba') == 'a1b1a1'"],"How do you know a run has ended?"),
 ("strings",5,"Return True if the brackets ()[]{} in the string are balanced.","balanced(s)","st, pair = [], {')': '(', ']': '[', '}': '{'}\n    for c in s:\n        if c in '([{':\n            st.append(c)\n        elif c in pair:\n            if not st or st.pop() != pair[c]:\n                return False\n    return not st",["balanced('([]){}') == True","balanced('(]') == False","balanced('((') == False"],"Which bracket must close first?"),
 ("lists",1,"Return the largest number in a non-empty list.","largest(nums)","return max(nums)",["largest([1,9,3]) == 9","largest([-5,-2]) == -2","largest([4]) == 4"],"What if all numbers are negative?"),
 ("lists",1,"Return a new list with every number doubled.","double_all(nums)","return [x * 2 for x in nums]",["double_all([1,2]) == [2,4]","double_all([]) == []","double_all([-1]) == [-2]"],"How do you build a new list?"),
 ("lists",2,"Remove duplicates but keep the original order.","unique(items)","return list(dict.fromkeys(items))",["unique([1,2,1,3,2]) == [1,2,3]","unique([]) == []","unique(['b','a','b']) == ['b','a']"],"How can you remember what you have seen?"),
 ("lists",2,"Return the average of the list, or 0 if it is empty.","average(nums)","return sum(nums) / len(nums) if nums else 0",["average([2,4]) == 3","average([]) == 0","average([5]) == 5"],"What happens when you divide by zero?"),
 ("lists",3,"Return the second largest distinct number, or None if there isn't one.","second_largest(nums)","u = sorted(set(nums))\n    return u[-2] if len(u) > 1 else None",["second_largest([1,3,3,2]) == 2","second_largest([5,5]) is None","second_largest([1,2]) == 1"],"What should happen with repeated values?"),
 ("lists",3,"Rotate the list to the right by k places.","rotate(items, k)","if not items:\n        return []\n    k %= len(items)\n    return items[-k:] + items[:-k]",["rotate([1,2,3], 1) == [3,1,2]","rotate([], 2) == []","rotate([1,2], 4) == [1,2]"],"What if k is bigger than the list?"),
 ("lists",4,"Return the indexes [i, j], i < j, of two numbers that add up to target, or [].","two_sum(nums, target)","seen = {}\n    for j, x in enumerate(nums):\n        if target - x in seen:\n            return [seen[target - x], j]\n        seen[x] = j\n    return []",["two_sum([2,7,11], 9) == [0,1]","two_sum([3,3], 6) == [0,1]","two_sum([1], 2) == []"],"What partner does each number need?"),
 ("lists",5,"Return the largest sum of a non-empty contiguous part of the list.","max_subarray(nums)","best = cur = nums[0]\n    for x in nums[1:]:\n        cur = max(x, cur + x)\n        best = max(best, cur)\n    return best",["max_subarray([-2,1,-3,4,-1,2,1]) == 6","max_subarray([-3,-1]) == -1","max_subarray([5]) == 5"],"When is it better to start again?"),
]

if __name__ == "__main__":
    with app.app_context():
        added = 0
        for topic, level, text, sig, body, checks, hint in Q:
            name = sig.split("(")[0]
            text = f"Write a function {sig}. {text}"
            solution = f"def {sig}:\n    {body}\n"
            tests = [f"assert {c}" for c in checks]
            if Question.query.filter_by(text=text).first():
                continue
            if not grade_submission(solution, tests)["correct"]:
                print("Skipped (failed its own tests):", name)
                continue
            db.session.add(Question(topic=topic, difficulty=level, text=text, starter_code=f"def {sig}:\n    pass\n",
                                    tests="\n".join(tests), reference_solution=solution, concept_question=hint))
            added += 1
        db.session.commit()
        print(f"Added {added} questions. Total: {Question.query.count()}")
