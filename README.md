# Random Website Explorer

A self-optimizing adaptive website discovery tool that learns linguistic patterns to find random websites more efficiently than pure randomness.

## What It Does

This tool implements **Linguistic Annealing** with **ML Pattern Learning** - an algorithm that starts with complete randomness but learns which patterns are more likely to resolve to real domains:

- 🎲 Starts with pure random alphanumeric strings
- 🧠 Learns from failures and adapts generation patterns
- 🤖 **NEW: ML-based pattern optimization with scikit-learn**
- 📊 Tracks success rates for different strategies
- 🔄 Dynamically adjusts character length and patterns
- 🌐 Discovers random websites you'd never find otherwise

## Features

### 🤖 Smart Pattern Learning (NEW)
- **Machine Learning Integration**: Uses Random Forest classifier to predict optimal patterns
- **Character N-gram Analysis**: TF-IDF vectorization of domain strings (1-3 char n-grams)
- **Pattern Probability Prediction**: Suggests best pattern for each domain
- **Incremental Training**: Learns from every successful discovery
- **Automatic Optimization**: Applies ML predictions when confidence > 60%

### 🎯 Performance & Reliability
- **Connection Pooling**: HTTP session reuse with retry logic (3 retries, 0.5s backoff)
- **DNS Caching**: 30-minute TTL cache to reduce lookup overhead
- **Multi-threading**: ThreadPoolExecutor for parallel processing (3 workers)
- **SQLite Database**: Persistent storage of all discoveries

### 🎨 Modern UI
- **Aero Frutiger Design**: Glass panel effects, soft gradients
- **Live Preview**: Watch AI generate domains in real-time
- **Card-based Discovery List**: Scrollable cards with Visit/Copy buttons
- **Pattern Visualization**: Dynamic weight distribution bars
- **📸 Website Screenshots**: Live screenshots displayed in each discovered site card

### 🖼️ Screenshot Capture (NEW)
- **Automatic Screenshots**: Each discovered website card shows a live screenshot
- **Headless Browser**: Uses Selenium with Chrome to capture pages
- **Async Loading**: Screenshots load in background without blocking UI
- **Caching**: Screenshots cached for fast display
- **Graceful Degradation**: Works without screenshots if Selenium unavailable

## How It Works

### Generation Patterns

The explorer uses 15 different generation strategies with adaptive weights:

1. **Random Alphanumeric** (30% initial): Pure chaos like `j8xk3qz9m`
2. **Syllable Patterns** (20%): Linguistic structures like `bivox42`
3. **Word + Number** (20%): Common pattern like `coffee2024`
4. **Two Words** (15%): Combinations like `bluefox` or `tech-hub`
5. **Word Mashups** (15%): Portmanteaus like `techno` + `digital` = `techtal`
6. **Brand Style**: Modern brand names (Spotify, Netflix pattern)
7. **Tech Terms**: Tech-focused domains (app, web, cloud, etc.)
8. **Acronyms**: IBM, CNN-style domains
9. **Phonetic Patterns**: Phoneme-based generation
10. **Reverse Domains**: Character/word reversals
11. **Consonant Clusters**: Heavy consonant patterns
12. **Vowel Reduction**: Shortened spellings (Tumblr pattern)
13. **Double Letters**: Repeated character patterns
14. **Numeric Insertion**: Numbers within words
15. **Compound Words**: Multi-word combinations

As the system finds successful domains, it increases the weight of patterns that work!

### ML Pattern Optimization

**How to Use:**
1. **Collect Data**: Run exploration to gather 10+ discoveries
2. **Train Model**: Click "🎓 Train Model" in ML Learning panel
3. **Enable Optimization**: Check "Use ML Optimization"
4. **Watch It Learn**: Model predicts best patterns for each domain

**Algorithm:**
- **TF-IDF Vectorizer**: Analyzes character patterns (1-3 grams)
- **Random Forest Classifier**: 50 estimators, max depth 10
- **Probability Threshold**: Uses ML suggestion when confidence > 60%
- **Pattern Weights**: Calculates optimized distribution from feature importance

### Adaptive Learning

- **Pattern Weighting**: Successful patterns get 15% weight boost
- **Length Reduction**: After 30 failures at same length, intelligently removes characters from end
- **Beginning Randomization**: Continuously mutates the start to maintain randomness
- **TLD Selection**: Prioritizes `.com` (50%) but tries others (.net, .org, .io, etc.)
- **ML Enhancement**: Overrides random selection when ML confidence is high

### Smart Reduction Strategy

When a pattern keeps failing:
1. First removes trailing numbers
2. Then removes parts after hyphens
3. Finally shortens character by character
4. Always randomizes beginning to avoid getting stuck

## Installation

### Basic (GUI Only)
```bash
# Standard library only
python random_website_explorer_gui.py
```

### Full Features (with ML + Screenshots)
```bash
# Install all dependencies
pip install scikit-learn numpy pillow selenium

# Install ChromeDriver for screenshots
# Windows: Download from https://chromedriver.chromium.org/
# Mac: brew install chromedriver
# Linux: sudo apt-get install chromium-chromedriver

# Optional: For better HTTP handling
pip install requests

# Run with full features
python random_website_explorer_gui.py
```

**Dependencies Explained:**
- `scikit-learn` + `numpy`: ML pattern learning
- `pillow`: Image processing for screenshots
- `selenium`: Web page screenshot capture
- `requests`: Enhanced HTTP handling with connection pooling
- ChromeDriver: Browser automation for screenshots (must match your Chrome version)
```

## Usage

```bash
python random_website_explorer.py
```

You'll be prompted:
- **Max attempts**: How many tries before stopping (or unlimited)
- **Auto-open**: Whether to open found sites in your browser automatically

### Example Output

```
🌐 Linguistic Annealing Website Explorer
============================================================
Starting adaptive random website discovery...

[    10] DNS: 0 (0.00%) | HTTP: 0 (0.000%) | Fail streak: 10
[    20] DNS: 1 (5.00%) | HTTP: 0 (0.000%) | Fail streak: 0

============================================================
✨ SUCCESS! Found website #1
============================================================
🌐 Domain: http://quickapp2024.com
📊 Type: parked/for-sale
🎲 Pattern: word_number
📈 Found after 23 attempts
============================================================
```

## Features

### Real-Time Statistics
- Live attempt counter
- DNS success rate (domain exists)
- HTTP success rate (actual website)
- Current failure streak

### Success Classification
Categorizes discovered sites:
- `active` - Working website
- `parked/for-sale` - Domain for sale
- `blocked/forbidden` - Access denied
- `404-page` - Domain exists but empty
- `http-error-XXX` - Various HTTP errors

### Discovery Logging
All found websites are saved to `website_discoveries.json`:

```json
[
  {
    "domain": "quickapp2024.com",
    "pattern": "word_number",
    "type": "parked/for-sale",
    "timestamp": "2025-12-03T10:30:45",
    "attempt": 23
  }
]
```

### Final Report
When stopped (Ctrl+C), shows:
- Total runtime and attempts
- Success rates
- Pattern performance breakdown
- List of discovered websites
- Attempts per second

## Expected Performance

Based on the adaptive algorithm:

- **Pure Random**: ~0.001% success rate (1 per 100,000 attempts)
- **Linguistic Annealing**: ~1-5% DNS success rate (1 per 20-100 attempts)
- **Actual Websites**: ~0.01-0.1% (most DNS hits are parked domains)

### Real-World Expectations

In a typical run:
- **10 attempts**: Probably nothing
- **100 attempts**: 1-5 domains exist (mostly parked)
- **1,000 attempts**: 10-50 domains, maybe 1-2 real websites
- **10,000 attempts**: 100-500 domains, 5-20 interesting sites

## The Philosophy

This project explores the intersection of:
- **Entropy vs. Intent**: The internet is designed to be navigable, not random
- **Computational Serendipity**: Can algorithms discover the unexpected?
- **Learning from Failure**: Turning billions of failures into insights

It's essentially teaching a monkey to type Shakespeare—but instead of books, it's finding websites, and instead of pure randomness, it's learning linguistic patterns!

## Advanced Usage

### Parallel Exploration
Run multiple instances to increase discovery rate:

```bash
# Terminal 1
python random_website_explorer.py

# Terminal 2
python random_website_explorer.py

# Terminal 3
python random_website_explorer.py
```

### Analysis Mode
Want to see what patterns work best? Run for 10,000 attempts and analyze `website_discoveries.json`:

```python
import json
from collections import Counter

with open('website_discoveries.json') as f:
    data = json.load(f)

patterns = Counter(d['pattern'] for d in data)
print("Most successful patterns:", patterns.most_common(3))
```

## Limitations

- **DNS Rate Limiting**: Includes 0.1s delay between attempts to be respectful
- **Timeout Protection**: 5-second HTTP timeout prevents hanging
- **No HTTPS**: Uses HTTP to avoid SSL certificate issues on random domains
- **Best Effort**: Some sites may block automated requests

## Legal & Ethical Notes

This tool:
- ✅ Only performs DNS lookups and HTTP HEAD/GET requests (public information)
- ✅ Includes user-agent headers
- ✅ Has rate limiting to avoid overwhelming DNS servers
- ✅ Doesn't exploit or attack—just discovers publicly accessible sites
- ⚠️ May find unusual or unexpected content (it's random!)
- ⚠️ Some sites may log your IP as a visitor

## Fun Facts

After running this, you'll discover:
- Most random domains are parked/for sale
- `.com` is still king (60% of real sites)
- Word+number combos like `coffee123` are extremely common
- Pure random strings almost never work
- The internet is simultaneously vast and highly structured

## Contributing

Ideas for enhancement:
- [ ] Add support for international domains (.de, .uk, etc.)
- [ ] Implement concurrent DNS lookups for speed
- [ ] Add ML model to predict domain validity
- [ ] Create visualization of discovery patterns
- [ ] Support emoji domains (🚀.ws)
- [ ] Add Markov chain word generation

## License

MIT - Do whatever you want with it!

## Inspiration

Based on the concept of **linguistic annealing** - starting with maximum entropy (pure randomness) and gradually "cooling" toward linguistic structures that humans naturally create when naming things.

---

*"In the vast randomness of possibility space, patterns emerge."*
