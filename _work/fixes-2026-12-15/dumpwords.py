import json, sys
w = json.load(open(sys.argv[1]))
print(len(w), 'words')
for x in w:
    print('  %6.2f-%6.2f %s' % (x['start'], x['end'], x['text']))
