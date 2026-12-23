# Releasing Vicehub

Every release tells people what changed in two places.

## 1. In the app: short and plain

The top section of `CHANGELOG.md` is what people see in the update window. Write it for someone who
will not read more than a few seconds:

- At most 5 bullets, the biggest new thing first.
- One short sentence or two per bullet, under 80 characters. Everyday words, no jargon.
- Say what the person can now do, not how it works.
- End with `More details: https://github.com/maddenaims/Vicehub/releases/tag/vX.Y.Z`
  (the app shows it as a "See more details" link).

## 2. On GitHub: the full story

Write everything else in `release-notes/vX.Y.Z.md`: how to use each feature, limits, fixes and
anything worth knowing. Use it as the body of the GitHub release for that tag.

## Steps

1. Change `VERSION`, `CHANGELOG.md` and add the file in `release-notes/`.
2. Run `python -m unittest discover tests`.
3. Push `main`, then push the tag `vX.Y.Z`.
4. Run `Build Standalone.ps1` and create the GitHub release with the installer and ZIP from `dist`.
