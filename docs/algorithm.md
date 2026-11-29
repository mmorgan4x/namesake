# How Namesake learns

All of the logic lives in `web/index.html` in plain JavaScript. It recomputes everything from the full rating history after each swipe. With a few hundred ratings and about 2,500 names, that takes a few milliseconds, and it means undo and changing a reason need no special handling.

## 1. Names as tags

Every name is a bag of tags, written `group:value`:

```
Hazel → syl:2  len:5  end:el  start:H  texture:balanced  stress:first
        pop:top100  era:e1900  trend:revival  spell:classic  nick:none
        gender:girl  origin:Germanic  style:nature
```

There are 14 groups (see [data.md](data.md)). Most have exactly one value per name. `origin` and `style` can have zero or several.

## 2. The profile: like rate per tag

For each tag the app counts weighted likes `L` and dislikes `D`. A love counts as 2 and a like or no counts as 1. Then:

```
p0      = your overall like rate                 (Laplace-smoothed)
p(tag)  = (L + K·p0) / (L + D + K)              K = 2.5 (7.5 for single first letters)
c(tag)  = logit(p(tag)) − logit(p0)              how much this tag moves you vs. your average
```

The smoothing pulls tags with little evidence toward your average, so one liked "Zelda" doesn't make every Z name a match. First letters get extra smoothing: there are about 20 of them, so any one letter's like rate is noisy, and early versions latched onto streaks like "you like K names" by chance.

### Separate profiles for girls and boys

Each rating records the gender you were choosing for (the Girls/Boys filter, or the name's majority gender when the filter is Both). The app builds two profiles. A rating counts with full weight toward its own gender and with partial weight toward the other:

| Groups | Weight toward the other gender |
|---|---|
| pop, trend, era, origin, spell | 0.6 |
| style, nick | 0.5 |
| gender (unisex-ness) | 0.4 |
| syl, stress | 0.25 |
| texture, len | 0.2 |
| start | 0.1 |
| end | 0.05 |
| shape, height, repeat | 0.4 |
| cap, vowels | 0.3 |

The baseline like rate `p0` also takes the other gender's ratings at half weight. The reasoning: someone who loves vintage names usually loves them for both genders, but "ends in -a" is a girls' signal and says almost nothing about boys. In the test, a user who likes girls' names ending in -a and boys' names ending in -n gets both learned, with none of the late boy suggestions ending in -a.

When the filter is **Both**, each name is scored with the profile for its majority gender.

## 3. What matters to you: group importance

Not every kind of tag matters to every person. Someone who likes 2-syllable names from all over the world cares about syllables, not origin. For each group:

```
spread(g)  = sqrt( Σ n(tag)·(p(tag) − p0)² / Σ n(tag) )   over the group's tags
imp(g)     = 0.15 + 0.85 · (spread(g) · n/(n+12)) / max over groups
```

A group whose values have very different like rates gets high importance. A group where you like everything about equally drops to the 0.15 floor. The `n/(n+12)` factor keeps a group from looking important while there's little evidence for it. The **My taste** tab shows these values directly.

## 4. Scoring a name

```
score(name) = Σ over groups  imp(g) · mean( c(tag) for the name's tags in g )
```

Taking the mean inside each group is deliberate. A name with four style tags shouldn't outweigh one with none just because it has more tags.

The "why" line on a card lists the top three tags by `imp(g)·c(tag)`, counting only tags with at least two ratings behind them.

## 5. Reasons limit what a "no" teaches

| Reason | Groups the "no" counts against |
|---|---|
| *(none given)* | all |
| Too common | pop, trend |
| Too unusual | pop, spell, trend |
| Don't like the sound | syl, len, end, start, texture, stress |
| Not my style | era, trend, origin, style, nick, gender |
| Spelling | spell (and the spelling family stays open) |
| Don't like how it looks | shape, height, cap, vowels, repeat, len, spell |
| Know someone | none |

Reasons can be changed after the fact (the reason bar stays up until the next swipe). Because the profile is recomputed from history, a changed reason takes effect immediately.

Removing a name from **My list** turns it into a "no" with reason *Know someone*, so it leaves the list without teaching a dislike.

## 6. Picking the next card

**Eligible names** match the gender filter (girls: ≥35% of births are girls; boys: ≤65%; both: all), haven't been rated, and belong to an open spelling family. A family closes after a plain "no" (unless the reason was *Spelling*) or once two members have been shown.

Each card is drawn in one of three modes:

| Mode | When | How |
|---|---|---|
| **Getting to know you** | first 12 ratings | maximizes coverage of tags not yet rated, and mostly skips names that are rare today |
| **Wildcard** | ~13% of later cards | maximizes uncertainty (tags with few ratings), excluding names you'd clearly dislike (`score > −0.6`) |
| **Match** | otherwise | `score + explore·uncertainty + noise`, with `explore = 0.9/√(1 + N/15)` shrinking as you rate more |

`uncertainty` is the mean over the name's tags of `1/√(1 + n(tag))`. The noise is a small random term, so the same profile doesn't produce the same order every time.

### "Too similar": spacing out the top candidates

First a hard rule: a name can't be the third in a row with the same first letter, unless nothing else is left. (A soft penalty alone let a 5-letter streak through in CI.)

Then the top 50 candidates are re-ranked against the last 12 cards shown:

```
value = v − 1.1·max similarity to recent − 0.3·(same first letter in last 5) − 0.12·max(0, same rhyme in last 5 − 2)

similarity(a, b) = 1    if same spelling family
                 + 0.9  if one is a nickname of the other
                 + 0.7  if the last two syllables sound identical (Ella / Stella / Bella)
                 + 0.25 if the last syllable rhymes and syllable counts match
                 + 0.15 if same first letter
                 + 0.35 × share of tags in common
```

The split, from the original design notes: **for learning, similar names are useful evidence. For showing, they're repetitive.** The profile happily learns from Ella and Stella together. The picker only keeps them from appearing back to back.

## 7. Preloading

The deck always holds two cards: the one on top and the next one, already built, sitting behind it (you can see its edge peeking out). On a swipe:

1. The rating is saved immediately.
2. The waiting card is promoted. If the swipe just closed its spelling family, a fresh pick replaces it. It takes input right away.
3. The old card finishes its fly-off animation on its own and is then removed.
4. The card after that is picked and built behind the new top card.

So fast swipes never wait for an animation. The trade-off is that the waiting card was picked before your latest swipe, so the profile always lags by one card.

## 8. Ranking the shortlist

The list is sorted by stars (a love starts at 4, a like at 3), then by an Elo rating from the "Which do you like more?" picker (K = 32, starting at 1000). Pairs are drawn from the top 12 and matched to a close rival, so each answer tells the app something. If you pick a name with fewer stars than its rival, there's a 50% chance it gains a star, so stars and head-to-head answers stay roughly in line.

## Known limits

- Tags are independent. "Ends in -a" and "3 syllables" are learned separately, so "likes -a only when it's long" can't be represented. A small logistic model or pairwise tag features would fix this once there's more data per user.
- No collaborative signal yet. "People who liked X also liked Y" needs many users and a backend. See the roadmap.
- The tests use a simulated user with one simple rule. Real tastes are messier, so tune the constants above against real swipe logs once they exist.
