"""Entry point: python art/render.py <output dir> [--preview]"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
out = os.path.abspath(sys.argv[1])
common.PREVIEW = "--preview" in sys.argv
import forest, character, post

raw, assets = f"{out}/raw", f"{out}/assets"
os.makedirs(raw, exist_ok=True)
os.makedirs(assets, exist_ok=True)
t = time.time()
character.all_character(assets)
print(f"character done in {time.time() - t:.0f}s", flush=True)
forest.layer_far(f"{raw}/raw_far.png")
forest.layer_mid(f"{raw}/raw_mid.png")
forest.layer_near(f"{raw}/raw_near.png")
print(f"layers done in {time.time() - t:.0f}s", flush=True)
for i in range(4):
    forest.pillar(i, f"{assets}/forest_rock{i}.png")
forest.cap(f"{assets}/forest_grass.png")
forest.barrier(f"{assets}/wall.png")
post.forest(raw, assets)
post.preview(assets, f"{out}/preview.png")
post.sheet(assets, f"{out}/sheet.png")
print(f"all done in {time.time() - t:.0f}s", flush=True)
