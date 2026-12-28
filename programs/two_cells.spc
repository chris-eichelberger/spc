# Two cells side by side, each undoing what the other does. Enzymes stay where they are put:
# a_to_b() fills the left cell and b_to_a() the right. A and B drift between them, so each cell
# holds mostly what it makes, and both go round for ever.

enzyme a_to_b():
  consume  A()
  when     chance($speed, 1000)
  emit     B()

enzyme b_to_a():
  consume  B()
  when     chance($speed, 1000)
  emit     A()
