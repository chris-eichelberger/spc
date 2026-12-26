# Fibonacci by recursion.
#   query(n)      "what is F(n)?"
#   answer(n, x)  "F(n) is x"
#   limit(n)      never build an answer beyond F(n)

# Answer the two easy cases, and split the others.
enzyme decon():
  consume  query(n)
  when     n < 2
  emit     answer(n, n)
  when     n >= 2
  emit     query(n - 1)  query(n - 2)

# Join two consecutive answers into the next, using up either one.
enzyme recon():
  consume one  answer(n, x)  answer(n + 1, y)
  keep         limit(max_n)
  when         n + 1 < max_n
  emit         answer(n + 2, x + y)
