import math

def normal_direction(word):
    x, y = ((word >> shift & 1023) / 511.5 - 1 for shift in (0, 10))
    z = 1 - abs(x) - abs(y)
    if z < 0:
        x -= math.copysign(-z, x)
        y -= math.copysign(-z, y)
    length = math.hypot(x, y, z)
    return (x/length, y/length, z/length)
