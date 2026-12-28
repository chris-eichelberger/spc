# How a cell traps sugar. Glucose can slip through the membrane, in or out. Inside, hexokinase adds a
# phosphate, and glucose with a phosphate cannot cross. So sugar flows in until almost none is left
# outside, though nothing pulls it in. In a real cell the phosphate comes from ATP, left out here.

enzyme hexokinase():
  consume  glucose()
  when     chance($speed, 1000)
  emit     glucose_phosphate()
