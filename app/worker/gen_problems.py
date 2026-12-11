"""문제 3개의 테스트케이스를 고정 시드로 만든다: python3 gen_problems.py"""
import json
import random

random.seed(20261211)


def dump(pid, title, tl, ml, tests):
    with open(f"problems/{pid}.json", "w") as f:
        json.dump({"id": pid, "title": title, "time_limit_ms": tl, "memory_limit_mb": ml, "tests": tests}, f)


# 1. A+B
t = []
for _ in range(10):
    a, b = random.randint(-10**9, 10**9), random.randint(-10**9, 10**9)
    t.append({"input": f"{a} {b}\n", "output": f"{a + b}\n"})
dump(1, "A+B", 1000, 64, t)

# 2. N개 수의 합 (입력이 큰 편: I/O 비용)
t = []
for n in (1, 10, 100, 1000, 5000, 10000, 20000, 50000, 100000, 100000):
    xs = [random.randint(-10**6, 10**6) for _ in range(n)]
    t.append({"input": f"{n}\n{' '.join(map(str, xs))}\n", "output": f"{sum(xs)}\n"})
dump(2, "N개 수의 합", 1000, 128, t)


# 3. N 이하 소수 개수 (CPU 비용: 체로 풀어야 시간 안에 들어온다)
def count_primes(n):
    if n < 2:
        return 0
    s = bytearray([1]) * (n + 1)
    s[0] = s[1] = 0
    for i in range(2, int(n ** 0.5) + 1):
        if s[i]:
            s[i * i::i] = bytearray(len(s[i * i::i]))
    return sum(s)


t = [{"input": f"{n}\n", "output": f"{count_primes(n)}\n"} for n in (1, 2, 10, 100, 1000, 10**4, 10**5, 10**6, 2 * 10**6, 3 * 10**6)]
dump(3, "N 이하 소수 개수", 1000, 128, t)
