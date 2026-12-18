SCALE_MIN = 1
SCALE_MAX = 10


def average(values):
    return sum(values) / len(values)


def weighted(values, weights):
    total = 0
    for i in range(len(values)):
        total = total + values[i] * weights[i]
    return round(total / sum(weights), 9)


def spread(values):
    return max(values) - min(values)


def places(scores):
    result = []
    for score in scores:
        better = 0
        for other in scores:
            if round(other, 6) > round(score, 6):
                better = better + 1
        result.append(better + 1)
    return result


def average_ranks(values):
    result = []
    for value in values:
        better = 0
        equal = 0
        for other in values:
            if round(other, 6) > round(value, 6):
                better = better + 1
            elif round(other, 6) == round(value, 6):
                equal = equal + 1
        result.append(better + (equal + 1) / 2)
    return result


def tie_correction(values):
    total = 0
    seen = []
    for value in values:
        key = round(value, 6)
        if key in seen:
            continue
        seen.append(key)
        t = 0
        for other in values:
            if round(other, 6) == key:
                t = t + 1
        total = total + t * t * t - t
    return total


def concordance(matrix):
    m = len(matrix)
    n = len(matrix[0])
    if m < 2 or n < 2:
        return None
    sums = []
    for j in range(n):
        sums.append(0)
    ties = 0
    for row in matrix:
        ranks = average_ranks(row)
        for j in range(n):
            sums[j] = sums[j] + ranks[j]
        ties = ties + tie_correction(row)
    mean = m * (n + 1) / 2
    s = 0
    for j in range(n):
        s = s + (sums[j] - mean) ** 2
    denominator = m * m * (n * n * n - n) - m * ties
    if denominator == 0:
        return None
    return 12 * s / denominator


def concordance_word(w):
    if w is None:
        return "не определить"
    if w >= 0.7:
        return "высокая"
    if w >= 0.4:
        return "средняя"
    return "низкая"
