# **Technical Context Brief for Building an AI Audio Mastering Tool**

Before writing code or selecting APIs, a building agent must correct a common premise error: **SoundCloud’s Dolby-powered mastering service is a stereo automated mastering tool, not a Dolby Atmos spatial audio mastering tool**1. Launched in July 2020, Mastering on SoundCloud applies automated stereo EQ, loudness, dynamics, and clarity adjustments via four named presets (*Clear Sky*, *Thunder*, *Sunroof*, and *Aurora*) plus an intensity control1. By contrast, Dolby Atmos is an object-based immersive audio format delivered as multi-channel ADM BWF master files with strict positional metadata, speaker/binaural rendering rules, and a −18 LKFS loudness target6.  
Additionally, the vendor landscape has shifted significantly as of late 2026\. Dolby has rebranded and redirected dolby.io and its Media API documentation to **Dolby OptiView** (optiview.dolby.com), a custom-priced enterprise platform focused on Streaming, Playback, and Advertising—leaving the legacy Dolby.io Music Mastering and Enhance APIs unmarketed and undocumented9. Rather than building a fragile wrapper around a legacy Dolby API, the recommended architecture for a new tool is a self-owned, **stereo-first automated mastering pipeline** built on deterministic reference matching or Differentiable DSP (DDSP) parameter prediction13, with Dolby Atmos treated explicitly as a separate, optional phase requiring dedicated object-based tooling6.

## **Core Distinction: Stereo AI Mastering vs. Dolby Atmos**

Conflating automated stereo mastering with Dolby Atmos will lead to incompatible signal chains, incorrect loudness targets, and mismatched delivery formats. The table below isolates the technical and economic boundaries between the two workflows so the building agent can scope Phase 1 (stereo) accurately and avoid architectural dead ends if Phase 2 (spatial) is requested later.

| Dimension | Stereo Automated Mastering (SoundCloud / RouteNote Model) | Dolby Atmos Spatial Audio Mastering |
| :---- | :---- | :---- |
| Primary Signal Architecture | 2-channel stereo PCM/compressed audio processed with EQ, compression, limiting, and stereo enhancement2 | Object-based immersive audio combining channel beds and dynamic objects described by positional metadata6 |
| Channel & Format Limits | Standard stereo outputs (WAV, FLAC, MP3, AIFF, AAC, OPUS, VORBIS)19 | Up to 128 channels (10 beds \+ 118 objects) in 24-bit/48 kHz PCM ADM BWF (.wav); 96 kHz optional for archival6 |
| Loudness & True Peak Target | Streaming cluster at −14 LUFS integrated (−16 LUFS for Apple Music), −1 dBTP (−2 dBTP if louder than −14 LUFS)20 | −18 LKFS integrated (loudest track targets −18 LKFS on albums), True Peak ≤ −1.0 dBTP (with tolerance)6 |
| Critical Metadata | Platform loudness tags, track ID3/container metadata20 | 24 fps timecode sync, exact stereo duration parity, Binaural Render Mode per bed/object (Off, Near, Mid, Far; non-automatable)6 |
| Legacy / Pro Tooling | Automated web services, DDSP, Matchering, or DAW plugins (e.g., iZotope Ozone)13 | Dolby Atmos Renderer (DAR) v5.x (\$299 USD) or Atmos-native DAWs (Pro Tools, Logic Pro, Nuendo, DaVinci Resolve)7 |
| Market Cost Benchmark | Free to \$7.99/track automated17; \~\$125/song average listed on a SoundBetter profile for human stereo mastering25 | \~\$1,300/song average listed on a SoundBetter profile for Dolby Atmos & immersive audio engineering25 |

Independent comparison guides through late 2026 advise against using general-purpose AI mastering for Dolby Atmos distribution, complex orchestral/classical works, or acoustic jazz—recommending Dolby-specific Atmos tools and human engineers instead, particularly as platforms like Apple Music promote and pay a premium for spatial audio submissions17.

## **Vendor, API & Competitive Landscape (Late 2026\)**

### **Dolby API and Renderer Status**

A future building agent must **not** assume self-serve access to the legacy Dolby.io Music Mastering API. While older developer repositories and Postman workspaces still describe the Music Mastering API as an async job-submission service using media URLs with polling or webhooks11, Dolby’s current developer domain (dolby.io) and Media API docs redirect to optiview.dolby.com9. All three OptiView product lines—Streaming, Playback, and Advertising—list custom enterprise pricing requiring sales contact10. An October 2026 check by Cleanvoice (a competing audio API vendor) found that a legacy Enhance API endpoint still responded with an authentication prompt, but Dolby no longer markets or documents it and has published no formal end-of-life date or migration guide9. On the desktop side, Dolby discontinued its \$50 USD upgrade path from legacy DAPS/DAMS licenses to Dolby Atmos Renderer (DAR) v5.x after June 30, 2025; DAR remains available at \$299 USD full price18.

### **Competitive Pricing and Feature Benchmarks**

The market splits into distribution-embedded mastering (SoundCloud, RouteNote), standalone AI mastering suites (LANDR, eMastered, Waves), and free/bundled tiers (BandLab, Logic Pro). Pricing and status below reflect the latest dates available in the underlying product pages and comparative reviews.

| Service / Platform | Pricing & Plan Model (Source Vintage) | Core Differentiators & Constraints |
| :---- | :---- | :---- |
| SoundCloud Mastering (Dolby) | Launch (July 2020): $4.99/track($3.99 extra for Pro Unlimited)5. Current plans page (2026): bundled as 1x/month on entry creator/DJ plans and 3x/month on the unlimited-uploads creator plan29 | 4 presets (*Clear Sky*, *Thunder*, *Sunroof*, *Aurora*), intensity control, integrated at track upload1 |
| RouteNote (Dolby Track Mastering) | \$7.99/track (launched April 22, 2025\)19 | Free 30s dynamic preview, genre, intensity, Stereo Image Enhancement toggle, platform LUFS presets; must master prior to release19 |
| Waves Online Mastering | $3.99singlemaster;~$2.99 at volume; \~\$1.99/track on \$71.64/yr Standard plan (Chartlex, Aug 2026\)17 | Pay-per-track stereo WAV delivery with free preview; strong fit for electronic, trap, and hip-hop17 |
| LANDR | Essentials \$13/mo or \$99/yr (MP3-only); Standard \$20/mo or \$144/yr (monthly WAVs); Pro \$25/mo (unlimited WAV/HD WAV) (Chartlex, Nov 2026\)17 | Ecosystem play bundling distribution, stem separation, synth, and reference mastering17 |
| BandLab Mastering | Free (Chartlex, verified Dec 25, 2026\)17 | 4 preset styles, real-time preview, unlimited usage; strong entry-level acquisition funnel17 |
| RoEx | Free AI mixing with 1 free mix download, plus pay-per-credit mastering or unlimited Pro tier (RoEx pricing page)32 | Specialist entrant pairing automated mixing and mastering17 |
| Chosen Masters | \$6/mo or \$25/yr (iSpyTunes review)31 | Fast (\<1 min) AI processing with engineer oversight positioning31 |
| CloudBounce | Shut down in 2025 (Chartlex, Dec 2026\)17 | Former SoundCloud-integrated rival (\$10/song or \$20/mo historically)17 |

Because SoundCloud and BandLab bundle or give away baseline mastering17, and Waves sets a paid floor around $1.99–$3.99 per WAV track17, a new standalone tool benefits from differentiating on workflow (reference-track matching, transparent parameter control, stem-aware processing) and keeping marginal compute costs low via self-hosted DSP/ML.

## **Recommended Technical Architecture & Signal Pipeline**

An AI agent building a production-ready stereo mastering tool should design an asynchronous job pipeline with six discrete stages. Every DSP and ML decision should preserve interpretability and prevent corrupted outputs.

### **1\. Ingestion, Normalization & Preview Clip Selection**

Accept lossless and lossy inputs matching industry norms: WAV, AIFF, FLAC, MP3, AAC, OGG, OPUS, and VORBIS19. Before running full-track mastering, decode to internal floating-point PCM and automatically isolate a representative 30-second preview segment containing high dynamic range (both quiet and loud passages), mirroring RouteNote’s preview workflow19. This minimizes preview latency and lets users audition changes before paying or exporting.

### **2\. Feature Extraction & Loudness Analysis**

Extract objective acoustic descriptors prior to processing: integrated loudness (LUFS/LKFS per ITU-R BS.1770), true peak (dBTP), crest factor, frequency-band energy / spectral balance, and stereo width14. pyloudnorm provides a lightweight Python loudness meter suitable for backend metering34. Avoid coupling business logic tightly to AGPL-licensed analysis libraries unless commercial licensing is resolved (see Open-Source Licensing below).

### **3\. Core Mastering Engine Paradigms**

Three viable approaches exist for the core audio processor. The building agent can treat them as progressive tiers rather than mutually exclusive choices:

| Paradigm | Core Mechanism & Open-Source Tools | Strengths | Limitations & Risks |
| :---- | :---- | :---- | :---- |
| Deterministic Reference Matching (Recommended MVP) | Algorithmic matching of loudness, tonal balance (EQ), and stereo width to a user- or preset-supplied reference track (e.g., *Matchering 2.0*)16 | Zero GPU training cost; predictable processing; directly supports reference-track uploads16 | Less adaptive to severely flawed mixes; fixed preset aesthetic unless paired with curated reference libraries |
| Differentiable DSP (DDSP) Parameter Prediction (Recommended V2) | Neural encoder (e.g., STFT CNN) predicts interpretable parameters for differentiable EQ, compressor, distortion, reverb, and stereo modules (e.g., *dasp-pytorch*, Apache 2.0)13 | Interpretable and editable parameters (supports intensity sliders); enables style transfer without black-box artifacts; GPU/CPU batched13 | Requires training with Audio Feature (AF) losses (crest factor, spectral balance, stereo width) rather than naive L1/L2 stereo MSE14 |
| Hybrid Stem-Aware / Plugin-Hosted Chain | Optional source separation (e.g., *htdemucs-ft-pytorch*, 9.19 dB median vocal SDR on MUSDB18-HQ) followed by VST3/AU hosting (*pedalboard* or *DawDreamer*)33 | Allows targeted stem-level tweaks and reuse of commercial C++ mastering plugins33 | Higher compute overhead; potential separation artifacts; *pedalboard* carries GPL-3.0 obligations33 |

Research from ISMIR 2024 (*Diff-MST*, Vanka, Steinmetz et al., arXiv:2407.08889) demonstrates that using a convolutional STFT encoder (Hann window N \= 2048, hop H \= 512\) feeding a differentiable mixing/mastering console in dasp-pytorch—trained with an Audio Feature (AF) loss covering crest factor, spectral balance, and stereo width—outperforms baselines at capturing reference dynamics and spatialization14. Conversely, directly modeling audio waveforms with black-box temporal convolutional networks (TCNs) risks entangling audio effects with musical content, reducing interpretability (arXiv:2511.08040v1)39. Note also that naive L1/L2 loss on stereo signals encourages neural models to pan elements toward the center, requiring stereo-invariant loss formulations36. For real-time browser or plugin deployment of trained differentiable graphs, work demonstrated at DAFx26 (September 2026\) shows compiling differentiable audio graphs (such as FLAMO, extendable to dasp) to FAUST DSP with stability certificates verified on the emitted single-precision parameters40.

### **4\. Platform Loudness Targeting & Limiting**

After tonal and dynamic shaping, apply final limiting and loudness scaling based on the user’s selected destination platform rather than chasing maximum loudness. As documented in Forasoft’s November 2026 specification audit, mastering a track to −8 LUFS causes streaming platforms targeting −14 LUFS to apply −6 dB of negative gain at playback—permanently discarding dynamic range while conferring zero volume advantage20.

| Platform / Format | Target Loudness | True Peak Ceiling | Normalization Behavior & Notes (as of Nov 2026\) |
| :---- | :---- | :---- | :---- |
| Spotify (Music) | −14 LUFS (Normal default) | −1 dBTP (−2 dBTP if \> −14 LUFS) | Up/down, album-aware (boost capped 1 dB below FS); also offers Loud (−11 LUFS, applies limiter) and Quiet (−19 LUFS); applies to lossless, not web player20 |
| SoundCloud | −14 LUFS | −1 dBTP (−2 dBTP if \> −14 LUFS) | First-party spec, applied at playback20 |
| Apple Music (Sound Check) | −16 LUFS | ≤ −1.0 dBTP (recommended) | Deliberate quieter outlier using loudness metadata20 |
| YouTube, TIDAL, Amazon Music | \~−14 LUFS | −1 dBTP recommended | Observed playback level; no published first-party target20 |
| Deezer | \~−15 LUFS | −1 dBTP recommended | Observed playback level; roughly 1 LU quieter than Spotify20 |
| Dolby Atmos Music (ADM BWF) | −18 LKFS integrated | ≤ −1.0 dBTP | Per-track, or loudest track at −18 LKFS for albums; 24-bit/48 kHz PCM6 |

### **5\. Automated QA & Output Integrity Guards**

Production mastering APIs risk serious trust damage when output verification is omitted. In a July 2026 user comment on RouteNote’s Dolby Track Mastering blog post, a customer reported receiving a corrupted 24-byte output file after paying \$7.99, compounded by unhelpful automated support19. The building agent should implement mandatory post-render validation before marking any job completed or billing the user:

> 1. Verify non-zero file size and valid container header matching the requested format.  
> 2. Confirm exact duration parity (within sample tolerance) and sample-rate match against the input file.  
> 3. Re-measure integrated LUFS and true peak (dBTP) on the rendered file to confirm spec compliance and absence of digital clipping or invalid samples.  
> 4. Enforce automatic retry or immediate billing rollback/credit refund if any check fails.

### **6\. Essential User-Facing Controls**

Synthesizing user expectations from SoundCloud, RouteNote, LANDR, eMastered, and Waves4, the minimum viable UI/API contract should support:

* Async upload/job submission returning a job ID with webhook or polling status updates11.  
* Automatic 30-second high-dynamic-range preview generation with real-time A/B toggling between original and mastered audio19.  
* A small set of curated presets/genres (e.g., 4 distinct sonic profiles) paired with a continuous intensity slider and an optional stereo-image enhancement toggle1.  
* Optional custom reference-track upload (a differentiating feature offered by eMastered and native to Matchering/DDSP)14.  
* Platform target preset selector (Spotify/SoundCloud −14 LUFS, Apple Music −16 LUFS, or custom LUFS slider)19.  
* Export in the uploaded format or lossless 24-bit WAV17.

## **Datasets, Open-Source Stack & Licensing Guardrails**

### **Open-Source Licensing Matrix**

Selecting audio libraries without tracking copyleft and patent obligations creates legal exposure for commercial products and investor due diligence41. The agent must respect the license boundaries summarized below and flag ambiguities for legal review.

| Library / Asset | Primary Role | License | Commercial SaaS & Distribution Impact |
| :---- | :---- | :---- | :---- |
| dasp-pytorch | Differentiable DSP effects (EQ, comp, distortion, stereo, reverb) in PyTorch13 | Apache 2.013 | Permissive; usable in closed-source commercial SaaS and distributed products13 |
| Matchering 2.0 | Reference-based stereo mastering algorithm16 | Open-source (confirm exact repo license prior to bundling) | Strong zero-GPU MVP baseline; verify repository LICENSE before commercial fork |
| FFmpeg | Audio decoding, resampling, container conversion44 | LGPL v2.1+ default; optional GPL v2+ modules46 | Avoid \--enable-gpl and \--enable-nonfree (e.g., libx264, libx265)46. Dynamic linking required if distributed; server-side SaaS processing does not generally trigger distribution clauses, though legal counsel should verify44 |
| pedalboard (Spotify) | Fast C++ audio I/O, built-in DSP, VST3/AU hosting (GIL-released, up to 300x faster than pySoX)33 | GPL-3.0 (bundles JUCE \+ VST3 SDK GPLv3)33 | Distributing closed-source binaries linked to it triggers GPL-3.0 copyleft; consult legal counsel before bundling in distributed apps or SaaS architectures |
| Essentia (MTG/UPF) | C++/Python audio feature extraction & MIR50 | **AGPL-3.0** (code); **CC BY-NC-SA 4.0** (pre-trained models)51 | **High SaaS risk**: AGPL carries network-use disclosure obligations. Pre-trained models are non-commercial unless a proprietary license is obtained from UPF52 |

### **Codec Patent Exposure (Separate from Software Licenses)**

Open-source software licenses do **not** grant patent rights to standardized media codecs42. On December 16, 2026, Via Licensing Alliance launched its unified **MPEG Audio** program, offering a single standard-essential patent (SEP) pool covering both **AAC** and **MPEG-H 3D Audio**, with founding licensors including Dolby Laboratories and ETRI55. If the tool offers commercial AAC encoding or distribution at scale, flag codec patent licensing for legal review—and consider prioritizing unencumbered formats (WAV, FLAC, OGG/OPUS) where feasible19.

### **Available Audio Datasets & Training Gaps**

No open-source dataset of paired raw pre-master and commercially mastered stereo releases was identified in the research materials reviewed. For model development, the agent should leverage established open audio datasets alongside self-supervised or synthetic pipelines:

* **MUSDB18-HQ**: Standard benchmark for stem separation evaluation (e.g., htdemucs-ft-pytorch)38.  
* **FMA (Free Music Archive)**: Large (161 genres, 106,574 30-second excerpts) and Medium (16 genres, 25,000 excerpts) subsets for genre conditioning and style encoders56.  
* **MTG-Jamendo**: 55,000 tracks tagged by genre, instrumentation, and mood56.

Because real-world mastering pairs are scarce, Diff-MST’s training paradigm—using real-world commercial tracks as style references and optimizing differentiable parameters via Audio Feature (AF) loss or synthetic effect randomization—is substantially more practical than supervised waveform regression14.

## **Actionable Implementation Sequence for the Next Agent**

To translate this research into working software without wasted cycles, execute the build in four gated phases:

> 1. **Architecture & Licensing Lock-In**: Confirm with the user whether Phase 1 targets **stereo mastering** (matching SoundCloud/RouteNote UX)4 or **Dolby Atmos spatial output**6. Lock in Apache 2.0 / MIT / BSD / LGPL-only components for the core engine (dasp-pytorch, pyloudnorm, LGPL FFmpeg), isolate any GPL-3.0 tools (pedalboard), and exclude AGPL Essentia code and CC BY-NC-SA models unless commercial licenses are acquired13.  
> 2. **Core Stereo Mastering Worker (MVP)**: Build a containerized Python audio worker accepting lossless/lossy files, decoding to floating-point PCM, extracting a dynamic 30-second preview clip19, executing reference-based matching (Matchering 2.0 architecture)16 against 4 curated genre/vibe reference profiles (plus optional user reference), and enforcing exact platform LUFS/dBTP targeting (−14 LUFS default, −16 LUFS Apple Music option, −1 dBTP / −2 dBTP ceilings)20.  
> 3. **Async API, Preview UX & Mandatory QA**: Wrap the worker in an async job queue supporting URL/object-storage uploads, webhooks/polling11, real-time A/B preview streaming, an intensity slider (blending dry/processed or scaling EQ/dynamics deltas), and strict output validation (non-empty file check, duration parity, BS.1770 LUFS/dBTP verification) to prevent corrupt-file delivery failures19.  
> 4. **V2 Upgrades (DDSP & Optional Spatial Companion)**: Replace or augment deterministic matching with a dasp-pytorch DDSP parameter-prediction network trained via AF loss for deeper mix-adaptive EQ, compression, and stereo enhancement13. Only if Dolby Atmos is explicitly scoped later, integrate ADM BWF validation/assembly workflows (24-bit/48 kHz, 24 fps, −18 LKFS, −1.0 dBTP, binaural metadata) alongside licensed Dolby Atmos Renderer tools6 rather than attempting to upmix stereo into fake Atmos.

**Explicit Warnings Before Coding**:

* Do not write client code against api.dolby.io Music Mastering docs without first verifying an active enterprise contract under Dolby OptiView9.  
* Do not cite or target CloudBounce as an active integration partner (shut down in 2025\)17.  
* Do not default masters hotter than −14 LUFS for general streaming unless the user explicitly opts into a loudness-tradeoff mode20.

#### **Works cited**

> 1. Mastering on SoundCloud, powered by Dolby Review, [https\://audiomediainternational.com/mastering-on-soundcloud-powered-by-dolby-review/](https://audiomediainternational.com/mastering-on-soundcloud-powered-by-dolby-review/)  
> 2. SoundCloud now offers Dolby audio mastering for \$5 per track, [https\://www\.engadget.com/soundcloud-mastering-service-dolby-130019867.html](https://www.engadget.com/soundcloud-mastering-service-dolby-130019867.html)  
> 3. Master your tracks directly on SoundCloud, powered by Dolby, [https\://news.dolby.com/en-WW/190438-master-your-tracks-directly-on-soundcloud-powered-by-dolby/](https://news.dolby.com/en-WW/190438-master-your-tracks-directly-on-soundcloud-powered-by-dolby/)  
> 4. SoundCloud can now automatically master your tracks as you, [https\://www\.musicradar.com/news/soundcloud-can-now-automatically-master-your-tracks-as-you-upload-them-using-dolby-technology](https://www.musicradar.com/news/soundcloud-can-now-automatically-master-your-tracks-as-you-upload-them-using-dolby-technology)  
> 5. SoundCloud Can Now Master Your Songs For You \- All Things Gear, [https\://allthingsgear.com/soundcloud-mastering/](https://allthingsgear.com/soundcloud-mastering/)  
> 6. Dolby Atmos Music Delivery Playbook, [https\://www\.dolby.com/siteassets/dolby-creator-lab/dolby-atmos-music-accelerator/dolby-atmos-music-delivery-playbook-1.pdf](https://www.dolby.com/siteassets/dolby-creator-lab/dolby-atmos-music-accelerator/dolby-atmos-music-delivery-playbook-1.pdf)  
> 7. Overview of Dolby Atmos Master File Formats, [https\://professionalsupport.dolby.com/s/article/Overview-of-Dolby-Atmos-Master-File-Formats](https://professionalsupport.dolby.com/s/article/Overview-of-Dolby-Atmos-Master-File-Formats)  
> 8. What Is Dolby Atmos? Recording Glossary \- The Barcoe Studio, [https\://www\.thebarcoe.studio/glossary/dolby-atmos/](https://www.thebarcoe.studio/glossary/dolby-atmos/)  
> 9. Dolby.io Alternative 2026: Replace the Enhance API \- Cleanvoice AI, [https\://cleanvoice.ai/dolby-io-alternative/](https://cleanvoice.ai/dolby-io-alternative/)  
> 10. Dolby OptiView vs Vapi (2026): Differences, Pricing &, [https\://www\.aicentralresources.com/compare/dolby-optiview-vs-vapi](https://www.aicentralresources.com/compare/dolby-optiview-vs-vapi)  
> 11. Dolby.io — independent third-party profile of a public API ... \- GitHub, [https\://github.com/api-evangelist/dolby-io](https://github.com/api-evangelist/dolby-io)  
> 12. Dolby Pricing & API Plans \| APIs.io, [https\://apis.io/plans/dolby/dolby-plans-pricing/](https://apis.io/plans/dolby/dolby-plans-pricing/)  
> 13. csteinmetz1/dasp-pytorch: Differentiable audio signal processors in, [https\://github.com/csteinmetz1/dasp-pytorch](https://github.com/csteinmetz1/dasp-pytorch)  
> 14. arXiv:2407.08889v1 \[eess.AS\] 11 Jul 2024, [https\://arxiv.org/pdf/2407.08889](https://arxiv.org/pdf/2407.08889)  
> 15. Style Transfer of Audio Effects with Differentiable Signal Processing, [https\://research.adobe.com/publication/style-transfer-of-audio-effects-with-differentiable-signal-processing/](https://research.adobe.com/publication/style-transfer-of-audio-effects-with-differentiable-signal-processing/)  
> 16. Matchering 2.0 \- Open Source Audio Matching and Mastering, [https\://www\.youtube.com/watch?v=8Su5STDYfcA](https://www.youtube.com/watch?v=8Su5STDYfcA)  
> 17. Best AI Mastering Services 2027: LANDR, eMastered, Waves, [https\://www\.chartlex.com/blog/money/ai-mastering-services-comparison-2026](https://www.chartlex.com/blog/money/ai-mastering-services-comparison-2026)  
> 18. Updates to DAMS/DAPS Upgrade Pricing, [https\://professionalsupport.dolby.com/s/article/Updates-to-DAMS-DAPS-Upgrade-Pricing](https://professionalsupport.dolby.com/s/article/Updates-to-DAMS-DAPS-Upgrade-Pricing)  
> 19. RouteNote launches Dolby Track Mastering: Professional-grade, [https\://routenote.com/blog/routenote-launches-dolby-track-mastering/](https://routenote.com/blog/routenote-launches-dolby-track-mastering/)  
> 20. LUFS targets per platform in 2026: Spotify, Apple Music, YouTube, [https\://www\.forasoft.com/learn/audio-for-video/articles-audio/lufs-targets-per-platform-2026](https://www.forasoft.com/learn/audio-for-video/articles-audio/lufs-targets-per-platform-2026)  
> 21. Dolby Atmos Audio Mastering – Quick Start Guide, [https\://contentguide.universalmusic.com/dolby-atmos-audio-mastering-quick-start-guide/](https://contentguide.universalmusic.com/dolby-atmos-audio-mastering-quick-start-guide/)  
> 22. Mastering for Streaming Platforms: Optimizing Sound Quality \| RMCAD, [https\://www\.rmcad.edu/blog/music-mastering-techniques-for-streaming-platforms/](https://www.rmcad.edu/blog/music-mastering-techniques-for-streaming-platforms/)  
> 23. Dolby Atmos Audio Best Practices \- UMG Content Guide, [https\://contentguide.universalmusic.com/dolby-atmos-audio-best-practices/](https://contentguide.universalmusic.com/dolby-atmos-audio-best-practices/)  
> 24. Paying for masters \- SoundCloud Help Center, [https\://help.soundcloud.com/hc/en-us/articles/360051015774-Paying-for-masters](https://help.soundcloud.com/hc/en-us/articles/360051015774-Paying-for-masters)  
> 25. Max Carola \- Producer \| Mixer \| AI Remakes \- Naples \- SoundBetter, [https\://soundbetter.com/profiles/1519-max-carola](https://soundbetter.com/profiles/1519-max-carola)  
> 26. awesome-audio/README.md at main \- DolbyIO \- GitHub, [https\://github.com/DolbyIO/awesome-audio/blob/main/README.md](https://github.com/DolbyIO/awesome-audio/blob/main/README.md)  
> 27. Dolby.io Media APIs \- Postman, [https\://www\.postman.com/dolbyio/dolby-io-media-apis/overview](https://www.postman.com/dolbyio/dolby-io-media-apis/overview)  
> 28. SoundCloud is now offering a music mastering service powered by, [https\://www\.musicbusinessworldwide.com/soundcloud-launches-new-music-mastering-service-powered-by-dolby/](https://www.musicbusinessworldwide.com/soundcloud-launches-new-music-mastering-service-powered-by-dolby/)  
> 29. SoundCloud Subscription Plans, [https\://soundcloud.com/company/plans/](https://soundcloud.com/company/plans/)  
> 30. SoundCloud partners with Dolby for integrated online mastering, [https\://mixdownmag.com.au/news/industry/soundcloud-partners-with-dolby-for-integrated-online-mastering-service/](https://mixdownmag.com.au/news/industry/soundcloud-partners-with-dolby-for-integrated-online-mastering-service/)  
> 31. The 7 Best Online Mastering Tools \| Music Mastering Services Ranked, [https\://www\.ispytunes.com/post/best-online-mastering-services](https://www.ispytunes.com/post/best-online-mastering-services)  
> 32. Pricing \| AI Mixing & Mastering Plans \| Automix \- powered by RoEx, [https\://automix.roexaudio.com/pricing](https://automix.roexaudio.com/pricing)  
> 33. GitHub \- spotify/pedalboard: A Python library for audio., [https\://github.com/spotify/pedalboard](https://github.com/spotify/pedalboard)  
> 34. Christian J. Steinmetz, [https\://www\.christiansteinmetz.com/](https://www.christiansteinmetz.com/)  
> 35. dasp, [https\://csteinmetz1.github.io/dasp-pytorch/](https://csteinmetz1.github.io/dasp-pytorch/)  
> 36. Automatic multitrack mixing with a differentiable mixing console of, [https\://christian-steinmetz.squarespace.com/s/ICASSP\_-Automatic-multitrack-mixing-with-a-differentiable-mixing-console-of-neural-audio-effects.pdf](https://christian-steinmetz.squarespace.com/s/ICASSP_-Automatic-multitrack-mixing-with-a-differentiable-mixing-console-of-neural-audio-effects.pdf)  
> 37. GitHub \- GareBear99/awesome-python-audio-science, [https\://github.com/GareBear99/awesome-python-audio-science](https://github.com/GareBear99/awesome-python-audio-science)  
> 38. README.md · StemSplitio/htdemucs-ft-pytorch at main \- Hugging Face, [https\://huggingface.co/StemSplitio/htdemucs-ft-pytorch/blob/main/README.md](https://huggingface.co/StemSplitio/htdemucs-ft-pytorch/blob/main/README.md)  
> 39. Automatic Music Mixing using a Generative Model of Effect ... \- arXiv, [https\://arxiv.org/html/2511.08040v1](https://arxiv.org/html/2511.08040v1)  
> 40. COMPILING DIFFERENTIABLE AUDIO GRAPHS TO REAL-TIME DSP, [https\://dafx26.mit.edu/assets/papers/DAFx26\_demo\_61.pdf](https://dafx26.mit.edu/assets/papers/DAFx26_demo_61.pdf)  
> 41. Understanding FFmpeg Licensing: What Developers Need to Know, [https\://hoop.dev/blog/understanding-ffmpeg-licensing-what-developers-need-to-know-before-shipping](https://hoop.dev/blog/understanding-ffmpeg-licensing-what-developers-need-to-know-before-shipping)  
> 42. FFmpeg License and Legal Considerations \- \[Swains\], [http\://www\.swains.plus.com/ffmpeg-test/legal.html](http://www.swains.plus.com/ffmpeg-test/legal.html)  
> 43. dasp-pytorch \- PyPI, [https\://pypi.org/project/dasp-pytorch/](https://pypi.org/project/dasp-pytorch/)  
> 44. Using LGPL in commercial software \- Medialooks, [https\://medialooks.com/lgpl](https://medialooks.com/lgpl)  
> 45. Interpretation of FFmpeg open source license and application risks, [https\://zebrasline.com/news/94963578-8f4d-402e-8fc2-0f35d5dfe94e/1734848653](https://zebrasline.com/news/94963578-8f4d-402e-8fc2-0f35d5dfe94e/1734848653)  
> 46. FFmpeg License and Legal Considerations, [https\://www\.ffmpeg.org/legal.html](https://www.ffmpeg.org/legal.html)  
> 47. FFmpeg/LICENSE.md at master \- GitHub, [https\://github.com/FFmpeg/FFmpeg/blob/master/LICENSE.md](https://github.com/FFmpeg/FFmpeg/blob/master/LICENSE.md)  
> 48. Can I use FFmpeg in a commercial product? \[closed\], [https\://video.stackexchange.com/questions/14802/can-i-use-ffmpeg-in-a-commercial-product](https://video.stackexchange.com/questions/14802/can-i-use-ffmpeg-in-a-commercial-product)  
> 49. [https\://raw.githubusercontent.com/spotify/pedalboard/d4e18fcf822e1602e014a24ddd670d8a9bf8a3f9/NOTICE](https://raw.githubusercontent.com/spotify/pedalboard/d4e18fcf822e1602e014a24ddd670d8a9bf8a3f9/NOTICE)  
> 50. GitHub \- MTG/essentia: C++ library for audio and music analysis, [https\://github.com/MTG/essentia](https://github.com/MTG/essentia)  
> 51. essentia/Essentia Licensing.txt at master · MTG/essentia \- GitHub, [https\://github.com/MTG/essentia/blob/master/Essentia%20Licensing.txt](https://github.com/MTG/essentia/blob/master/Essentia%20Licensing.txt)  
> 52. Licensing Essentia — Essentia 2.1-beta6-dev documentation, [https\://essentia.upf.edu/licensing\_information.html](https://essentia.upf.edu/licensing_information.html)  
> 53. Essentia models — Essentia 2.1-beta6-dev documentation, [https\://essentia.upf.edu/models.html](https://essentia.upf.edu/models.html)  
> 54. Is there any safer way to include FFMpeg in commercial applications?, [https\://stackoverflow.com/questions/31358284/is-there-any-safer-way-to-include-ffmpeg-in-commercial-applications](https://stackoverflow.com/questions/31358284/is-there-any-safer-way-to-include-ffmpeg-in-commercial-applications)  
> 55. Via Licensing Alliance launches MPEG Audio program ... \- ip fray, [https\://ipfray.com/via-licensing-alliance-launches-mpeg-audio-program-offering-combined-aac-and-mpeg-h-3d-audio-pool-license/](https://ipfray.com/via-licensing-alliance-launches-mpeg-audio-program-offering-combined-aac-and-mpeg-h-3d-audio-pool-license/)  
> 56. datasets \- audio content analysis, [https\://www\.audiocontentanalysis.org/datasets](https://www.audiocontentanalysis.org/datasets)  
> 57. Style Transfer of Audio Effects with Differentiable Signal Processing, [https\://www\.researchgate.net/publication/365080713\_Style\_Transfer\_of\_Audio\_Effects\_with\_Differentiable\_Signal\_Processing](https://www.researchgate.net/publication/365080713_Style_Transfer_of_Audio_Effects_with_Differentiable_Signal_Processing)