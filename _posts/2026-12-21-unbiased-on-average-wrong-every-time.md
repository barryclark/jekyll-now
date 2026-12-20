---
layout: post
title: "Unbiased on Average, Wrong Every Time"
thumb: /images/interface/thumb.svg
summary: "My boundary finder put the line in the right place on average and in the wrong place at every moment. A fake membrane with a planted answer showed why."
---

These days I build pricing models. The first thing I do with any new estimator is run it on data where I already know the answer: simulate from known parameters, fit, and see what comes back. A good score on a test set does not tell you that the estimator measures what you think it measures. I learned that early in my PhD.

The task sounded simple. Cell membranes split into two kinds of patch, and I wanted to find the line between them in a computer simulation: where it is and how wide it is. The trouble was that nobody could check the answer, because nobody knew where the true line was.

So I built a fake membrane where I drew the line myself, and ran my method on it. On average it put the line in the right place, within a fraction of a molecule. In any single snapshot it was off by about one molecule's width. And it reported every line as about three molecules wide, even one that was less than one molecule wide. An estimator can be unbiased on average and still wrong every time.

### The problem

A cell membrane is a thin sheet made of fat-like molecules called lipids. Some lipids pack tightly and stand straight; others are kinked and loose. With the right mix, the sheet splits into patches, a bit like oil and vinegar: tightly packed *ordered* patches and loose *disordered* ones. Biologists care because these patches help organise what happens on the cell surface.

The patches are not pure. In the membrane I studied, the ordered side was only about three-quarters tight lipids, and the disordered side still held about 40% of them. So a single lipid does not tell you which patch it sits in. You have to look at its neighbourhood.

My question was where the line between two patches is in a computer simulation, and how wide it is. The energy per unit length of that line, the line tension, helps decide how big patches grow, so the line matters. The catch is that in a real simulation nobody knows the true line. Every line-finding method I read about was judged by how its output looked.

### Planting the answer

So I built a fake membrane where I set the line myself:

- **Two kinds of particle.** I call them O (a tight lipid) and D (a loose one). They have the same size and the same pull on each other, so left alone they mix evenly.
- **An outside push.** A force pushes O particles toward the middle half of the box and D particles toward the outer halves. Between the halves is a ramp of a width I choose. That ramp is the planted interface.

{% include interface-sketch.html %}

I set each half to copy the real membrane: the middle about 77% O and slightly denser, the outer halves about 61% D and slightly looser. The push holds them there and is the only thing that separates the two sides, so I know exactly where the line is and how wide it is.

How deep should the push be? At balance, moving one O particle from the outer half to the middle must cost nothing overall. So the depth of the energy well equals the difference in chemical potential, the free-energy cost of adding one more O particle, between the two sides:

<div class="eq">\[ \Delta E_{\mathrm{well}} = \mu_{\mathrm{O,\ outer}} - \mu_{\mathrm{O,\ middle}} \]</div>

### The method

The boundary finder had two steps, the same ones you would use on a real membrane.

1. **Label each particle by its neighbourhood.** A small neural network looked at a particle's own kind and the kinds of its 30 nearest neighbours, and said "middle side" or "outer side". On uniform samples of each side it was right 99% of the time.
2. **Draw the line.** Each particle's label was first smoothed over time: a running median over N simulation frames, so one odd frame cannot flip it. The line between the two labels was then drawn with a support vector machine, a standard classifier that places the boundary with the widest margin between two groups. That step follows [Iyer, Tripathy and Srivastava (2018)](https://doi.org/10.1016/j.bpj.2018.05.021). Finally the line was smoothed over M frames.

### The result

I planted three widths, roughly one, two and four particle diameters (0.4, 0.8 and 1.6 nm). To measure a width I used the usual 10–90 rule: the distance over which the share of D particles climbs from 10% to 90% of the way between the two sides.

{% include interface-width-figure.html %}

The planted profiles measured 0.33, 0.65 and 1.17 nm. The method returned 1.12, 1.15 and 1.25 nm at default settings, and between 0.84 and 1.28 nm over every N and M I tried. It read about 1.1 nm whatever I planted. It could not tell a one-molecule interface from a two-molecule one.

On average the line was in the right place, within about an eighth of a molecule's width. But in any one snapshot it missed by about one molecule's width, and it missed in a telling way. Wherever random clumping made a spot look extra ordered or extra disordered, the line moved to sit right against it. In other words, it followed the noise.

You can see this in the share of each kind of particle against distance from the line:

<img src="{{ '/images/interface/kymograph.png' | relative_url }}" alt="Share of D and O particles against distance from the planted line (left) and from the found line (right)">
<p class="meta" style="margin:-14px 0 22px">Blue (LD): share of D particles. Orange (LO): share of O particles. Left: measured from the planted line. Right: measured from the line the method found, N = 100, M = 30. Dotted lines are straight-ramp guides. Distance is in ångström (Å): one particle is about 4 Å across.</p>

The planted profile on the left is a clean step. Around the found line, on the right, the share of D dips from 0.23 to 0.17 about four molecules before the line and overshoots from 0.61 to 0.68 about four molecules after it. Those are the clumps the line chased, averaged over the run. The step itself is about twice as wide as the planted one.

Here is the method at work. Blue dashes mark the planted ramp; green and red are the lines the method found. Watch how much they wiggle.

<video src="{{ '/images/interface/video1.mp4' | relative_url }}" poster="{{ '/images/interface/video1-poster.jpg' | relative_url }}" autoplay loop muted playsinline preload="none"></video>

<p class="meta" style="margin:-14px 0 22px">Dots are coloured by the side the network assigned. Sped up 2×.</p>

### Where the error came from

To split the blame, I gave the line-drawing step perfect labels. With up to 6 ns of time smoothing, the profile came out almost identical to the planted one. So the line drawing was fine, and the labels were the problem.

Each side is a mix, so its composition fluctuates from place to place, and those fluctuations are about as wide as the line itself. A method that reads composition cannot tell the real edge from a passing clump of the same size. A different clustering method I tried, DBSCAN, was even less stable.

My report put it less politely: "Whoever calculated line tension using composition before was more likely calculating line noise."

### What I would tell 2021 me

- **Plant the answer before you trust the estimate.** The network scored 99% on its test data and still could not see the line I was looking for.
- **Test each step alone.** The perfect-label run was the most useful run in the project. It showed where the error lived.
- **Check the spread, not just the mean.** The line's average position was spot on, but in any frame it was off by about as much as the width I wanted to measure. More smoothing did not fix it: changing N and M moved the width by a few tenths of a nanometre at most.
- **Some noise is in the system, not the method.** Later I gave the classifier more information about each lipid than its neighbours' kinds. It did not help, because the fluctuations are about as wide as the line. Knowing that was the useful result.
