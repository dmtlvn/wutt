---
wutt:
  requires: [index.md]
---
# Memory model

Memory has 4 channels with 32 banks each, and each bank has a 32-byte row.
Tiles are loaded through the IO queue, so bank conflicts stall the IO queue.
