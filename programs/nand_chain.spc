# NAND stages in series. wire(stage, x) is a signal of 0 or 1 at one stage.
# The original experiment uses nand(0, 1) and nand(1, 2).

# Combine two signals from one stage, and replace either with the result at the next.
enzyme nand(from, to):
  consume one  wire(from, x)  wire(from, y)
  emit         wire(to, not (x and y))
