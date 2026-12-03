from types import SimpleNamespace as S_
from verify import find_first_breakpoint

def mk(n, form): return S_(number=n, sympy_form=form)

# Your actual attempt: wrong at step 2
print(find_first_breakpoint("2*x + 5 = 15", [
    mk(1, "2*x + 5 = 15"), mk(2, "2*x = 15 + 5"), mk(3, "2*x = 20"), mk(4, "x = 10")]))

# A correct attempt
print(find_first_breakpoint("2*x + 5 = 15", [
    mk(1, "2*x + 5 = 15"), mk(2, "2*x = 15 - 5"), mk(3, "2*x = 10"), mk(4, "x = 5")]))

# Quadratic, correct, factorised then solved
print(find_first_breakpoint("x**2 - 5*x + 6 = 0", [
    mk(1, "(x-2)*(x-3) = 0"), mk(2, "x = 2 or x = 3")]))

# Quadratic with an error: sign slip when factorising
print(find_first_breakpoint("x**2 - 5*x + 6 = 0", [
    mk(1, "(x+2)*(x+3) = 0"), mk(2, "x = -2 or x = -3")]))