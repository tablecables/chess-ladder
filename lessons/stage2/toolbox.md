# Toolbox for the Stage 2 kernel

The few pieces of Python this kernel needs, each on an example that has nothing to do with chess. The agent shows these in chat before the attempt. None of it is hidden: look back at this page whenever you like.

## Walk two lists together with `zip`

```python
prices = [2.0, 0.5, 3.0]
counts = [1, 4, 2]
for price, count in zip(prices, counts):
    print(price * count)        # 2.0, then 2.0, then 6.0
```

## Add things up with `sum`

```python
total = sum(price * count for price, count in zip(prices, counts))
print(total)                    # 10.0
```

The same thing written as a loop:

```python
total = 0.0
for price, count in zip(prices, counts):
    total += price * count
```

## Unpack a pair as you loop

```python
people = [("ann", 31), ("bob", 27)]
for name, age in people:
    print(name, age)            # ann 31, then bob 27
```

## The length of a list, and an average

```python
ages = [31, 27, 44]
print(len(ages))                # 3
print(sum(ages) / len(ages))    # 34.0
```

## Copy a list before you change it

```python
original = [10, 20, 30]
same = original                 # not a copy: a second name for the same list
same[0] = 99
print(original)                 # [99, 20, 30]   the original changed too

original = [10, 20, 30]
copy = list(original)           # a real copy
copy[0] = 99
print(original)                 # [10, 20, 30]   untouched
```

## Change one item by its position

```python
temps = [18.0, 21.0, 19.5]
for i in range(len(temps)):     # i is 0, then 1, then 2
    warmer = list(temps)
    warmer[i] += 1.0
    print(warmer)               # [19.0, 21.0, 19.5], then [18.0, 22.0, 19.5], then [18.0, 21.0, 20.5]
```

## Build a new list

```python
doubled = []
for t in temps:
    doubled.append(2 * t)
print(doubled)                  # [36.0, 42.0, 39.0]

doubled = [2 * t for t in temps]    # the same, in one line
```

## Powers and the natural logarithm

```python
import math
print(3 ** 2)                   # 9      "to the power of"
print(10 ** 0.5)                # 3.1622...   the square root of 10
print(math.log(10))             # 2.3025...   the natural logarithm of 10
```

## Call one of your own functions from another

```python
def area(width, height):
    return width * height

def paint_needed(width, height):
    return area(width, height) / 10     # one litre covers 10 square metres

print(paint_needed(5, 4))       # 2.0
```
