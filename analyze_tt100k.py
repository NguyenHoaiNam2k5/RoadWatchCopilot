import json
from collections import Counter

with open('/home/t9/code/P-162/data/raw/tt100k_2021/annotations_all.json', 'r') as f:
    data = json.load(f)

class_counts = Counter()
for img_id, img_info in data['imgs'].items():
    for obj in img_info.get('objects', []):
        class_counts[obj['category']] += 1

print("Total classes:", len(class_counts))
print("Top 60 classes:")
for k, v in class_counts.most_common(60):
    print(f"{k}: {v}")
