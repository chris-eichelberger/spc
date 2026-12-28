# NAND and NOR share the same wires. wire(x) is a signal of 0 or 1.
# On its own, NAND settles at 62% ones and NOR at 38%. Each works on what the other has made.

# Combine two signals, and replace either with the result.
enzyme nand():
  consume one  wire(x)  wire(y)
  emit         wire(not (x and y))

enzyme nor():
  consume one  wire(x)  wire(y)
  emit         wire(not (x or y))
