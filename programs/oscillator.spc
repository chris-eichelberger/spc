# A simple harmonic oscillator, one integration step per reaction.
#   oscillator(t x v)   time, position (centred on 50), velocity (offset by 1000)
# Integers cannot go negative, so each update tests the sign and then adds or subtracts.

enzyme update:
  IF( MATCH(oscillator(int int int))
    COMPLEX(
      DENATURE($1)
      EMIT( oscillator(
        ADD(GETCHILD($1 0) 1)

        # position
        IF( LT( ADD( DIVIDE(GETCHILD($1 2) 2) ABSDIFF(GETCHILD($1 1) 50) ) 500 )
          SUBTRACT(
            GETCHILD($1 1)
            DIVIDE( MULTIPLY( GETCHILD($1 1) $omega_numerator ABSDIFF(GETCHILD($1 1) 50) )
                    50 $omega_denominator )
            DIVIDE( MULTIPLY( $omega_numerator
                              ABSDIFF( ADD( DIVIDE(GETCHILD($1 2) 2) ABSDIFF(GETCHILD($1 1) 50) )
                                       500 ) )
                    $omega_denominator ) )
          ADD(
            SUBTRACT(
              GETCHILD($1 1)
              DIVIDE( MULTIPLY( GETCHILD($1 1) $omega_numerator ABSDIFF(GETCHILD($1 1) 50) )
                      50 $omega_denominator ) )
            DIVIDE( MULTIPLY( $omega_numerator
                              ABSDIFF( ADD( DIVIDE(GETCHILD($1 2) 2) ABSDIFF(GETCHILD($1 1) 50) )
                                       500 ) )
                    $omega_denominator ) ) )

        # velocity
        IF( GT( 2 DIVIDE(GETCHILD($1 1) 25) )
          ADD(
            GETCHILD($1 2)
            MULTIPLY( ABSDIFF(GETCHILD($1 1) 50) ABSDIFF(2 DIVIDE(GETCHILD($1 1) 25)) ) )
          SUBTRACT(
            GETCHILD($1 2)
            MULTIPLY( ABSDIFF(GETCHILD($1 1) 50) ABSDIFF(2 DIVIDE(GETCHILD($1 1) 25)) ) ) )
      ) ) ) )
