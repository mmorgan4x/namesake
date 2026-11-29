# Roadmap

## Now: v0.1 (this repo)

Single-player web app, `localStorage` only, 2,458 US names, the tag-based taste model, reasons, spelling families, a shortlist with stars and head-to-head picks.

## Next

### Partner linking (the core idea)
- Accounts and a small backend. Supabase (Postgres + auth + realtime) fits: ratings in one table, and realtime shows a match as soon as the other parent swipes.
- Link by invite code or link. **Only mutual likes are revealed.** Never show your partner's rejections.
- **Names you'd both like:** score unseen names against both profiles and rank by the *lower* of the two scores. That surfaces names neither parent has seen yet that both will probably like.
- A shared Top 5, built with the same head-to-head picker run across both partners.

### Better learning
- Swap independent per-tag counts for a small per-user logistic regression, so it can learn combinations ("likes -a, but only when it's long").
- Once there are users: **"people who liked X also liked Y."** Train name embeddings on co-likes. This picks up vibe that hand-written tags miss, and it's usually the strongest signal once data exists.
- A 1–5 rating mode as an alternative to swipes, for users who want it.

### Better data
- Newest SSA year (see [data.md](data.md)), plus AI-assisted origin, meaning and style tags for every name.
- Pronunciation respellings and meanings on cards.
- An optional **last-name check**: rhythm with the surname, the same sound running from first name into last, alliteration, and bad initials (A.S.S.).
- Sibling-name compatibility for kid #2.

### App
- Installable PWA (manifest + offline cache) so it lives on the home screen.
- Export or import the list (JSON or a share link) as a stopgap before accounts.

## Competitive landscape (checked Nov 2026)

Swiping with partner matching is crowded: Kinder, BabyName – find it together, Baby Name Match, Stork, Nomie, Babblr, Baby Name Collab, Namekin, and BabyCenter's app. Several say they learn your taste: Baby Name Genius (Nametrix), Nameberry's app, Namely, CharliesNames, KiddoName.

From their store listings, none appear to offer:
1. reasons that change what a "no" teaches (especially *Know someone*)
2. a visible taste profile that explains itself
3. "names you'd both like" suggestions rather than just a list of matches
4. spelling families and spacing of similar names
5. head-to-head ranking for the Top 5

These are store-listing claims only. Worth trying Baby Name Genius and Nameberry hands-on before building partner mode.
