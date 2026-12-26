# NAND that works only when a cofactor is at hand. The cofactor is not used up.

enzyme nand():
  consume one  wire(x)  wire(y)
  keep         cofactor()
  emit         wire(not (x and y))
