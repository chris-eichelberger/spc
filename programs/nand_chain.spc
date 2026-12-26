# Two NAND stages in series: A + A -> B, then B + B -> C.
# Each reaction binds two inputs and replaces one of them, chosen at random, with the result.

enzyme nand_ab:
  IF( AND( MATCH(A(int)) MATCH(A(int)) )
    COMPLEX(
      EMIT( B( NOT( AND( GETCHILD($1 0) GETCHILD($2 0) ) ) ) )
      IF( RANDOM DENATURE($1) DENATURE($2) ) ) )

enzyme nand_bc:
  IF( AND( MATCH(B(int)) MATCH(B(int)) )
    COMPLEX(
      EMIT( C( NOT( AND( GETCHILD($1 0) GETCHILD($2 0) ) ) ) )
      IF( RANDOM DENATURE($1) DENATURE($2) ) ) )
