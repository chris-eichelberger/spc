# Fibonacci by recursion.
#   query(n)      "what is F(n)?"
#   answer(n x)   "F(n) is x"
#   limit(n)      a cofactor: never build an answer beyond F(n)

# query(0) and query(1) are answered directly; query(n) splits into query(n-1) and query(n-2).
enzyme decon:
  IF( MATCH(query(int))
    COMPLEX(
      IF( OR( EQUAL(GETCHILD($1 0) 0) EQUAL(GETCHILD($1 0) 1) )
        EMIT( answer( GETCHILD($1 0) GETCHILD($1 0) ) )
        COMPLEX(
          EMIT( query( SUBTRACT(GETCHILD($1 0) 1) ) )
          EMIT( query( SUBTRACT(GETCHILD($1 0) 2) ) ) ) )
      DENATURE($1) ) )

# answer(n x) + answer(n+1 y) -> answer(n+2 x+y), using up one input at random.
enzyme recon:
  IF( AND( MATCH(answer(int int))
           MATCH(answer( ADD(GETCHILD($1 0) 1) int ))
           MATCH(limit(int))
           LT( GETCHILD($2 0) GETCHILD($3 0) ) )
    COMPLEX(
      EMIT( answer( ADD(GETCHILD($2 0) 1)
                    ADD(GETCHILD($1 1) GETCHILD($2 1)) ) )
      IF( RANDOM DENATURE($1) DENATURE($2) ) ) )
