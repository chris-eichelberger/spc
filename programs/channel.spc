# How a nerve signal lets sodium into a muscle cell. The receptor is a channel in the cell's
# membrane, open only while it holds acetylcholine, which the nerve releases. Sodium then drifts in,
# as there is more of it outside. An enzyme beside the channels breaks the acetylcholine down, so
# they close again and the sodium stays where it is.

enzyme receptor():
  keep     acetylcholine()
  when     chance($bind, 1000)
  hold
  when     chance($release, 1000)
  release

enzyme esterase():
  consume  acetylcholine()
  when     chance($break_down, 1000)
  emit     choline()
