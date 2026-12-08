from utils.helpers import add, greet


class Calculator:
    def __init__(self):
        self.history = []

    def calculate(self, a, b):
        result = add(a, b)
        self.history.append(result)
        return result


def main():
    calc = Calculator()
    print(calc.calculate(2, 3))
    print(greet("RepoMind"))