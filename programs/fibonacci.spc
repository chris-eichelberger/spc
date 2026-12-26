# Fibonacci by recursion. Every query ends up as exactly one answer, and nothing else is left over.
#   query(n)      "what is F(n)?"
#   sum(n)        "F(n) is waiting for F(n - 1) and F(n - 2)"
#   answer(n, x)  "F(n) is x"

# Answer the two easy cases. Split the others into two smaller queries and a sum to be done.
enzyme split():
  consume  query(n)
  when     n < 2
  emit     answer(n, n)
  when     n >= 2
  emit     sum(n)  query(n - 1)  query(n - 2)

# Do a sum, once both of its answers are in.
enzyme join():
  consume  sum(n)  answer(n - 1, x)  answer(n - 2, y)
  emit     answer(n, x + y)
