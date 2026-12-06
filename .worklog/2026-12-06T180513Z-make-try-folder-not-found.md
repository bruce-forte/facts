# make try: folder not found

**Their words:**

> the demo prompt doesn't work, I get:
> [pasted: terminal output of `make try P=~/larisel`, try-plugin printing its usage text and make failing with Error 2, about 6 lines]

**What I did:**

- I checked the folder they named: it does not exist in their home folder; the project is under their projects folder. `try-plugin` prints its usage text for a missing folder, which hides the cause.
- I added a check to the `try` and `try-nopython` targets in the Makefile that says "no such folder" instead.

**Files changed:**

- Makefile

**Where it stands:** waiting for them to run the M0 demo with the right path. Nothing is committed.
