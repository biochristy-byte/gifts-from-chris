# Features to emotion: an evidence reference for ears

Purpose: tell ears which measured audio features predict which emotional readings, how strongly, and where the evidence runs out. Every claim carries a citation and a grade.

Grades: **strong** (meta-analysis, wide replication, or a factorial study with large effects); **moderate** (several studies agree, or one well-controlled study); **weak** (one study, a pilot, or a cross-domain inference); **contested** (studies disagree on direction or existence). "(primary)" marks sources read in full text.

---

## 1. The models ears should report against

**Valence and arousal (Russell 1980).** Affect lies on a circle defined by pleasant-unpleasant and activated-deactivated. Most music emotion research and every MIR benchmark uses these two axes. Grade: strong, as a working frame.

**Two kinds of arousal (Thayer 1989; Schimmack & Grob 2000).** Thayer separated energetic arousal (tired to awake) from tense arousal (relaxed to tense). Schimmack & Grob found that a three-dimensional model (pleasure, awake, tense) could not be collapsed into two. Ilie & Thompson 2006 support the split for music: in their study fast music raised energy *and* tension, while loud music raised energy, tension *and* pleasantness. Grade: moderate.

**But in music ratings, tension mostly mirrors negative valence.** In Eerola, Lartillot & Toiviainen 2009 (primary), expert ratings of film soundtrack excerpts showed tension and valence correlated at r = -0.83, activity and tension at r = 0.57, and valence and activity were nearly independent (r = -0.08). A third dimension added nothing over two for mapping basic emotions, except anger (+5% variance). Eerola & Vuoskoski 2011 reached the same verdict. Grade: **contested**. Practical reading: ears may report tension, but must not treat it as independent evidence. It is close to "minor, dark, unstable, and active".

**GEMS (Zentner, Grandjean & Scherer 2008).** Nine music-specific felt emotions: wonder, transcendence, tenderness, nostalgia, peacefulness, power, joyful activation, tension, sadness, grouped as sublimity, vitality and unease. It beat general-purpose scales at predicting felt emotion. Grade: moderate. The CLAP mood words sit closer to GEMS than to basic emotions.

**Basic emotions in performance (Juslin & Laukka 2003, primary).** A meta-analysis of 41 music performance studies and 104 vocal studies. Performers communicated anger, fear, happiness, sadness and tenderness to listeners with overall decoding accuracy of pi = 0.88 for music, on par with voice (pi = 0.90 within culture). Sadness was decoded best (pi = 0.93 in music), tenderness worst (0.81 unweighted). Grade: strong.

**BRECVEMA (Juslin 2013).** Eight mechanisms by which music *induces* (not just expresses) emotion. Here is each one, with what audio measurement can reach:

| Mechanism | What triggers it | Can ears measure it? |
|---|---|---|
| Brainstem reflex | Sudden, loud, fast-onset or dissonant sounds | Yes: jumps in short-term LUFS, sharp attacks, peaks |
| Rhythmic entrainment | Strong pulse that bodies lock to | Partly: tempo, beat regularity, pulse clarity |
| Evaluative conditioning | Past pairing of this music with good or bad events | No |
| Contagion | Voice-like expressive cues the listener mirrors | Yes: the Juslin & Laukka cue code (tempo, level, timbre, attack) |
| Visual imagery | Pictures the music evokes | No |
| Episodic memory | "Our song" memories | No |
| Musical expectancy | Confirmed or violated predictions | Partly: harmonic surprise from the chord timeline |
| Aesthetic judgment | Appraisal of skill, beauty, novelty | No |

Grade: moderate as a taxonomy; critics note it predicts little about how mechanisms interact. Ears can reach about three and a half of the eight.

## 2. Perceived versus felt emotion

Perceived emotion is what the music expresses; felt emotion is what the listener experiences (Gabrielsson 2002). They often match but need not.

- Felt ratings were *stronger* than perceived on pleasure and *weaker* on arousal; fearful music was perceived as negative and felt as positive (Kallinen & Ravaja 2006). Grade: moderate.
- Across 16 comparisons from 19 studies, the relationship is richer than Gabrielsson's four categories (Schubert 2013). Grade: moderate.
- Sad music is the standard mismatch: sadness dominated felt responses, alongside nostalgia, peacefulness and wonder, and enjoyment tracked Openness and Empathy (Vuoskoski et al 2012, 148 listeners). Sachs, Damasio & Habibi 2015 propose that it restores homeostatic balance. Grade: moderate for the mixed response, weak for any one explanation.

**For ears:** every audio-derived reading is a prediction of *perceived* emotion. Felt emotion depends on the listener, the context and the mechanisms ears cannot see. Label outputs "expresses" or "sounds", never "makes the player feel".

## 3. Cue by cue

Directions are for perceived emotion. "Relative importance" uses Eerola, Friberg & Bresin 2013 (primary) where it applies: a factorial study with 200 stimuli in which mode, tempo, register, dynamics, articulation and timbre were each varied, and linear models explained 77-89% of rating variance. Their overall ranking: **mode > tempo > register > dynamics > articulation > timbre**.

### Mode (major / minor)
- Major: happier and more positive. Minor: sadder and more negative. In Eerola et al 2013, mode alone carried squared semipartial r of 0.48 for happy and 0.54 for sad, the largest single cue in the study. Grade: **strong** (also Gabrielsson & Lindström 2010; Webster & Weir 2005).
- Mode is a valence cue, not an arousal cue: mode and harmonic complexity separated positive from negative, tempo and accentuation separated high from low arousal (Gomez & Danuser 2007). Grade: strong.
- Minor themes sit about 1.1 semitones lower with slightly smaller intervals than major themes (Huron 2008, 9,788 themes), matching sad speech. Minor arrives bundled with other sad cues. Grade: moderate.
- Mode sensitivity is learned, appearing around age 7-8 (Gerardi & Gerken 1995). Grade: moderate.
- **For ears:** at low key confidence the major/minor call is a coin flip between relative keys (Ab major and F minor share every pitch). Shrink the mode weight sharply.

### Tempo
- Faster means higher arousal: strong, across every source (Juslin & Laukka 2003; Gabrielsson & Lindström 2010; Schubert 2004; Gomez & Danuser 2007).
- Faster also leans happier. In Eerola et al 2013, tempo had sr² = 0.12 for happy and 0.21 for sad (slow = sad). Grade: strong for the happy-sad axis.
- Faster music is also heard as more tense (Ilie & Thompson 2006). Grade: moderate.
- Breathing, heart rate and blood pressure rose with tempo (Bernardi, Porta & Sleight 2006). Grade: moderate.
- **For ears:** Eerola et al 2013 coded tempo as notes per second (1.2 to 6), which maps to `onsets_per_sec`. librosa often reports half or double tempo, so cross-check the two.

### Loudness level
- Louder means higher arousal. Schubert 2004, using continuous ratings, found loudness was the *dominant* predictor of arousal change, ahead of tempo, with listeners responding within 0 to 1 s of a sudden loudness change. Grade: **strong**.
- Louder music was also rated more pleasant and more tense (Ilie & Thompson 2006). Grade: moderate.
- In the factorial study, dynamics mattered for scary (louder) and peaceful (softer), with almost no effect on happy or sad (Eerola et al 2013). The authors call this contrary to earlier hypotheses. Grade: moderate.
- **For ears:** integrated LUFS is mostly a mastering decision. The 12 library tracks span only -15.2 to -13.7 LUFS, so between tracks it carries almost no signal. Loudness *within* a track (sections, swells) is what matters.

### Loudness variability and dynamic range
- Much sound-level variability marks anger and fear; little variability marks sadness and tenderness (Juslin & Laukka 2003, Table 11). Grade: moderate.
- Sudden loudness increases and crescendos are among the most reported triggers of chills (de Fleurian & Pearce 2021, review), along with new instruments or voices entering. Grade: moderate.
- **For ears:** `loudness_range_lu` captures the spread, not the shape. A slow crescendo and random loud hits can share one LRA. A short-term loudness slope detector would separate them.

### Articulation (staccato / legato)
- Staccato: happiness, anger, fear. Legato: sadness, tenderness (Juslin & Laukka 2003, Table 9: legato appeared for sadness in 14 studies). Grade: strong.
- In the factorial study, articulation had small effects (sr² 0.02 to 0.04), with staccato leaning happy (Eerola et al 2013). Grade: moderate as a weak cue.
- ears does not measure articulation. See recommended features.

### Timbre and brightness (spectral centroid, high-frequency energy)
- Much high-frequency energy marks anger; little marks sadness, tenderness and fear (Juslin & Laukka 2003, Table 11). Grade: moderate.
- For isolated instrument sounds, a few features (high-to-low frequency energy ratio, attack slope, spectral regularity) predicted 50-57% of valence and energy arousal (Eerola, Ferrer & Alluri 2012). Arousal correlates strongly with the high-to-low energy ratio in polyphonic timbre (Alluri & Toiviainen 2010, as cited there). Grade: moderate.
- Darker timbre contributed to sad ratings; brighter timbre lowered peaceful ratings (sr² = 0.13; Eerola et al 2013). Grade: moderate.
- Brightness is better treated as an arousal cue with a mild negative pull on calm and tender readings than as a valence cue.

### Roughness and dissonance (not measured)
- Aversion to roughness (beating between close partials) looks more universal than preference for consonance. The Tsimane of Bolivia showed no preference for consonant chords but did dislike roughness (McDermott et al 2016). Grade: moderate.
- In Western listeners, consonance preference tracks harmonicity, not beating (McDermott, Lehr & Oxenham 2010). Grade: moderate.
- Preference for dissonance follows an inverted U: mild dissonance is liked more than none, heavy dissonance less (Lahdelma & Eerola 2016). Grade: moderate.
- A roughness term appeared in the audio model for anger (Eerola et al 2009). Grade: weak.

### Pitch height and register (not measured)
- High pitch goes with happiness and low pitch with sadness, in both voice and composed music (Juslin & Laukka 2003). In the factorial study register was the third most important cue overall and the largest structural cue for scary (low register, sr² = 0.15; Eerola et al 2013). Grade: strong.
- **Contested for pleasantness:** Ilie & Thompson 2006 found *lower* pitched music rated more pleasant, the reverse of speech. Register helps sort happy from sad and scary, but it is not a simple valence slider.

### Melodic contour
- Rising contours go with active emotions, falling with sadness and tenderness (Juslin & Laukka 2003, called preliminary). Grade: weak. Only adults rate ascending melodies happier (Gerardi & Gerken 1995). Grade: moderate.

### Harmonic complexity and chord change rate
- Harmonic complexity sorts valence more than arousal (Gomez & Danuser 2007). Grade: moderate.
- Chord-level pleasure depends on expectation. Over 80,000 chords from Billboard pop, a chord gave most pleasure when it was surprising after a predictable context, or expected after an uncertain one (Cheung et al 2019). Grade: moderate.
- No controlled study was found that ties harmonic rhythm (chords per minute) to arousal. A 2024-era review that kept 21 of 685 screened papers still called the roles of rhythm and harmony in arousal unclear. Grade: **weak**. Treat `chord_changes_per_min` as a small arousal and activity hint, nothing more.

### Rhythmic regularity and syncopation
- Microstructural irregularity (timing variability) marks fear, and to a lesser extent sadness and anger; regularity marks happiness and tenderness (Juslin & Laukka 2003, Tables 9 and 11). Grade: moderate.
- Medium syncopation gives the most pleasure and urge to move; both too little and too much give less (Witek et al 2014, 50 drum breaks). Grade: moderate.
- Groove ratings across five genres tracked two measures: event density between beats and beat salience. Microtiming played no significant role (Madison et al 2011). Grade: moderate.
- **For ears:** `beat_regularity` measures how steady the beat tracker's inter-beat intervals are. On quantized game music it saturates: the 12 library tracks span only 0.946 to 0.983. It cannot detect syncopation, which lives *inside* the beat grid. Low weight; a syncopation feature is recommended.

### Event density and onset rate
- Eerola et al 2013 coded tempo as note rate, so its effects transfer to `onsets_per_sec`. Grade: strong. Event density predicts groove (Madison et al 2011). Grade: moderate.

### Attack sharpness
- Fast tone attacks: anger and happiness. Slow attacks: sadness and tenderness (Juslin & Laukka 2003, Table 11). Attack slope was one of the top predictors of affect for instrument sounds (Eerola, Ferrer & Alluri 2012). Grade: moderate.

### Accent and percussion
- Accentuation and rhythmic articulation were most tied to physiological arousal (Gomez & Danuser 2007). Grade: moderate. `percussive_share` and the drums stem share are unvalidated proxies. Grade: weak.

### Vibrato
- Anger and fear: large or fast vibrato; sadness: small and slow (Juslin & Laukka 2003, Table 9). Singer studies disagree. Grade: **contested**.

### Instrumentation and voice
- A new voice or instrument entering is a frequent chill trigger (de Fleurian & Pearce 2021). Voice-likeness drives contagion (Juslin & Laukka 2003). Grade: moderate.
- Instrument choice (flute, horn, trumpet) was the weakest of the six factorial cues (Eerola et al 2013). Grade: moderate.

### Reverb
- Longer reverb raised GEMS "sublimity" in recorded music (Wilkie & Harrison 2025). Grade: weak. Instrument-tone studies disagree on pleasantness (Mo et al 2016). Grade: contested.

### Silence
- When music stopped, breathing, heart rate and blood pressure fell *below* the pre-music baseline (Bernardi, Porta & Sleight 2006). Grade: moderate. Ears does not yet count rests.

## 4. Interactions

The headline is that cues mostly *add*. Juslin & Lindström 2010 (eight cues) and Eerola et al 2013 both found interactions contributed little. In Eerola et al, no two-way interaction survived correction across 84 tests. Grade: strong. So a weighted sum is a defensible first model.

The exceptions that matter:

| Combination | Reading | Source and grade |
|---|---|---|
| Fast + major | Happy, joyful activation | Hunter, Schellenberg & Schimmack 2008, 2010; strong |
| Slow + minor | Sad | Same; strong |
| Fast + minor | **Mixed** happy and sad, often agitated | Hunter et al 2008; moderate |
| Slow + major | **Mixed**, reads as tender or peaceful | Hunter et al 2008; moderate |
| Fast + loud + bright + staccato + sharp attack | Anger, aggression | Juslin & Laukka 2003 Table 11; strong |
| Fast + soft + irregular | Fear | Juslin & Laukka 2003; moderate |
| Slow + soft + dark + legato | Tender if major, sad if minor | Juslin & Laukka 2003; Eerola et al 2013; strong |
| Low register + minor + loud | Scary | Eerola et al 2013; moderate |
| Mode x tempo, register x mode | Small, uncorrected interactions for happy and sad | Eerola et al 2013; weak |

A fast minor track is not "half happy": listeners feel both at once.

## 5. What audio measurement can and cannot tell us

**Arousal is predictable from audio. Valence mostly is not.**

| Study | Arousal | Valence |
|---|---|---|
| Yang et al 2008, pop, support vector regression | R² 0.58 | R² 0.28 |
| Panda & Paiva 2011, same data, feature selection | R² 0.63 | R² 0.36 |
| Schubert 2004, continuous ratings, four pieces | 33-73% per model | worse than arousal |
| MediaEval 2015 best system (Aljanaki, Yang & Soleymani 2017, primary) | r = 0.66 | r = 0.12 |
| Eerola et al 2009, 110 film excerpts, expert raters (primary) | R² 0.85 (activity) | R² 0.72 |

Why the gap:
- Arousal rides on loudness, tempo, onset density and brightness, physical quantities a spectrogram captures directly (Schubert 2004; Gomez & Danuser 2007).
- Valence rides on mode, harmony, expectation and context, which are learned and listener-dependent. The DEAM authors call valence "much more difficult to model than arousal" (Aljanaki et al 2017).
- The one high valence result (0.72) came from film music picked for emotional clarity and rated by music students. Game music is closer to film music than to pop, so ears may beat the MIR averages on valence. Grade: weak, by analogy.

What audio cannot reach: felt emotion (section 2); four BRECVEMA mechanisms (conditioning, imagery, memory, aesthetic judgment); familiarity, which changes pleasure while the waveform stays the same (section 6); and culture. Tempo and complexity cues carry joy, sadness and anger across cultures (Balkwill & Thompson 1999; the Mafa of Cameroon, Fritz et al 2009), but mode-based valence is learned (Gerardi & Gerken 1995). Arousal cues travel; valence cues travel less.

**Rule for ears:** report arousal with a confidence about one step higher than valence. Never present a valence number without the mode confidence beside it.

## 6. Loops, repetition and familiarity

This matters most for game music, where a 90-second loop may play for 40 minutes.

**Exposure raises liking, then can lower it.**
- Under *focused* listening, liking for real music rose and then fell as exposures accumulated, an inverted U. Under *incidental* listening, liking simply rose with exposure (Szpunar, Schellenberg & Pliner 2004). Grade: moderate.
- This is the most useful single finding for game music. Players listen incidentally, attention on the game, which predicts slow wear while the music stays in the background. Music that pulls attention (busy melody, loud hooks, a jarring seam) moves the player into focused listening, where the downturn arrives.
- Familiarity was the single strongest predictor of liking in one study, regardless of complexity (Madison & Schiölde 2017). Grade: moderate.

**Complexity follows an inverted U.**
- Moderate arousal potential (novelty, complexity, uncertainty) gives the most pleasure (Berlyne 1971). Of 57 music studies, 50 fit a segmented inverted U, 5 were mixed, 2 did not (Chmiel & Schubert 2017). It may break down for extreme stimuli (Chmiel & Schubert 2018). Grade: strong for the shape.
- Repetition lowers felt complexity, so a slightly too-complex track can grow into the sweet spot while a simple one tips into boredom.

**Repetition is also what makes sound musical:** looped speech starts to sound sung, and rated musicality rises with repeats (Margulis 2014; Simchy-Gross & Margulis 2017). The enemy is attention-grabbing repetition.

**Loop fatigue in games is real but unmeasured.** Player interviews show players tolerate repetition and understand why it exists, but can become over-familiar with a looping track (Dutta 2020, thesis). Expressive variation in rendering was less noticeable during gameplay than in isolated listening, yet it still changed how repetitive players judged the music (Worrall 2025, thesis). No controlled study was found that measures how many loops it takes before fatigue starts. Grade: weak.

**Loop-risk signals ears can measure:** loop length and section count; within-loop loudness range (flat gives the ear nothing); salient events per minute (loudness jumps, stem entrances); lead prominence (vocals and "other" shares); and the seam, where a click or level jump forces focused listening once per loop.

## 7. Chills and peak moments

- Dopamine is released in the striatum at peak moments: caudate during anticipation, nucleus accumbens at the peak (Salimpoor et al 2011). Grade: strong.
- Triggers: crescendos, sudden loudness rises, unexpected harmonies, texture changes, new voices or instruments (de Fleurian & Pearce 2021; Grewe et al 2007). Grade: moderate.
- Chills come more often with sad than happy music (Panksepp 1995), but his "separation call" explanation failed a direct test (Kemp 2025, thesis). Grade: moderate; mechanism contested.
- Huron 2006 (ITPRA) reads frisson as a fast fear-like reaction to surprise that slower appraisal judges safe. Grade: moderate as theory.
- **For game music:** peaks belong to set pieces (boss reveals, victory stingers), not loops. A loop built for chills gives them twice, then grates.

## 8. Sources

Full text read: Eerola, Friberg & Bresin 2013 (Frontiers in Psychology 4:487); Juslin & Laukka 2003 (Psychological Bulletin 129:770-814); Eerola, Lartillot & Toiviainen 2009 (ISMIR 2009, 621-626); Aljanaki, Yang & Soleymani 2017 (PLoS ONE). Every other source is cited inline and was checked at abstract level or through citing reviews.
