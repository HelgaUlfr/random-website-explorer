#!/usr/bin/env python3
"""
Linguistic Annealing Website Explorer - GUI Version
A self-optimizing random website discovery tool with live monitoring interface.
Modern Aero Frutiger Design
"""

import random
import socket
import time
import json
import webbrowser
import threading
from datetime import datetime, timedelta
from collections import defaultdict
from typing import Dict, List, Callable
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, font as tkfont
import functools
import re
import sqlite3
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor, as_completed
try:
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False
    print("requests library not available, falling back to urllib")

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.ensemble import RandomForestClassifier
    import numpy as np
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    print("scikit-learn not available, ML pattern learning disabled")

try:
    from PIL import Image, ImageTk
    import io
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    print("PIL not available, screenshots will be disabled")

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.common.exceptions import WebDriverException, TimeoutException
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False
    print("Selenium not available, screenshots will be disabled")


class DiscoveryDatabase:
    """SQLite database for storing and managing discoveries"""
    
    def __init__(self, db_path='discoveries.db'):
        self.db_path = db_path
        self.create_tables()
    
    @contextmanager
    def get_connection(self):
        """Context manager for database connections"""
        conn = sqlite3.connect(self.db_path)
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()
    
    def create_tables(self):
        """Create necessary database tables"""
        with self.get_connection() as conn:
            conn.execute('''CREATE TABLE IF NOT EXISTS discoveries
                (id INTEGER PRIMARY KEY AUTOINCREMENT,
                 domain TEXT UNIQUE,
                 pattern TEXT,
                 site_type TEXT,
                 quality_score INTEGER,
                 discovery_time TIMESTAMP,
                 content_hash TEXT,
                 http_status INTEGER,
                 tld TEXT,
                 has_ssl INTEGER,
                 content_length INTEGER)''')
            
            conn.execute('''CREATE INDEX IF NOT EXISTS idx_pattern 
                ON discoveries(pattern)''')
    
    def add_discovery(self, discovery_info):
        """Add a new discovery to the database"""
        try:
            with self.get_connection() as conn:
                conn.execute('''INSERT OR REPLACE INTO discoveries 
                    (domain, pattern, site_type, discovery_time, 
                     content_hash, http_status, tld, has_ssl, content_length)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                    (discovery_info.get('domain'),
                     discovery_info.get('pattern'),
                     discovery_info.get('type'),
                     discovery_info.get('timestamp'),
                     discovery_info.get('content_hash', ''),
                     discovery_info.get('http_status', 200),
                     discovery_info.get('tld', ''),
                     discovery_info.get('has_ssl', 0),
                     discovery_info.get('content_length', 0)))
        except sqlite3.IntegrityError:
            pass  # Domain already exists
    
    def get_discoveries_by_pattern(self, pattern):
        """Get all discoveries for a specific pattern"""
        with self.get_connection() as conn:
            cursor = conn.execute(
                'SELECT * FROM discoveries WHERE pattern = ? ORDER BY discovery_time DESC',
                (pattern,))
            return cursor.fetchall()
    
    def get_statistics(self):
        """Get comprehensive statistics"""
        with self.get_connection() as conn:
            stats = {}
            cursor = conn.execute('SELECT COUNT(*) FROM discoveries')
            stats['total_discoveries'] = cursor.fetchone()[0]
            
            cursor = conn.execute(
                'SELECT pattern, COUNT(*) as cnt FROM discoveries GROUP BY pattern ORDER BY cnt DESC LIMIT 5')
            stats['top_patterns'] = cursor.fetchall()
            
            return stats
    

class ConnectionManager:
    """Manages HTTP connections with pooling and retry logic"""
    
    def __init__(self):
        if REQUESTS_AVAILABLE:
            self.session = requests.Session()
            retry = Retry(
                total=3,
                backoff_factor=0.5,
                status_forcelist=[500, 502, 503, 504]
            )
            adapter = HTTPAdapter(
                max_retries=retry,
                pool_connections=10,
                pool_maxsize=100
            )
            self.session.mount('http://', adapter)
            self.session.mount('https://', adapter)
            self.use_requests = True
        else:
            self.use_requests = False
    
    def get(self, url, timeout=5, headers=None):
        """Perform HTTP GET with connection pooling"""
        if self.use_requests:
            return self.session.get(url, timeout=timeout, headers=headers, allow_redirects=True)
        else:
            # Fallback to urllib
            import urllib.request
            req = urllib.request.Request(url, headers=headers or {})
            return urllib.request.urlopen(req, timeout=timeout)
    
    def close(self):
        """Close session"""
        if self.use_requests and hasattr(self, 'session'):
            self.session.close()


# DNS Cache with TTL
DNS_CACHE = {}
DNS_CACHE_TTL = timedelta(minutes=30)

def cached_dns_lookup(domain: str) -> tuple:
    """Cached DNS lookup with TTL"""
    current_time = datetime.now()
    
    # Check cache
    if domain in DNS_CACHE:
        ip, timestamp = DNS_CACHE[domain]
        if current_time - timestamp < DNS_CACHE_TTL:
            return ip, True  # Return cached result
    
    # Perform lookup
    try:
        ip = socket.gethostbyname(domain)
        DNS_CACHE[domain] = (ip, current_time)
        return ip, False  # New lookup
    except socket.gaierror:
        DNS_CACHE[domain] = (None, current_time)
        return None, False


class FilterRules:
    """Custom filtering rules for domain generation"""
    
    def __init__(self):
        self.blocked_words = set()
        self.allowed_tlds = ['.com', '.net', '.org', '.io', '.co', '.app', '.xyz', '.online']
        self.min_length = 3
        self.max_length = 20
        self.required_patterns = []
        self.excluded_patterns = []
        self.use_custom_rules = False
    
    def should_skip(self, domain: str) -> bool:
        """Check if domain should be skipped based on rules"""
        if not self.use_custom_rules:
            return False
        
        # Check TLD
        if not any(domain.endswith(tld) for tld in self.allowed_tlds):
            return True
        
        # Get base domain (without TLD)
        base = domain.split('.')[0] if '.' in domain else domain
        
        # Check length
        if len(base) < self.min_length or len(base) > self.max_length:
            return True
        
        # Check blocked words
        if any(word in base for word in self.blocked_words):
            return True
        
        # Check excluded patterns
        for pattern in self.excluded_patterns:
            if re.search(pattern, base):
                return True
        
        # Check required patterns (at least one must match if any defined)
        if self.required_patterns:
            if not any(re.search(pattern, base) for pattern in self.required_patterns):
                return True
        
        return False


class DiscoveryQueue:
    """Manage a queue of domains to check in parallel"""
    
    def __init__(self, explorer, batch_size=10):
        self.explorer = explorer
        self.batch_size = batch_size
        self.queue = []
        self.results = []
        
    def add_domain(self, domain):
        """Add domain to processing queue"""
        self.queue.append(domain)
        
    def process_batch(self):
        """Process a batch of domains in parallel"""
        from concurrent.futures import as_completed
        
        batch = self.queue[:self.batch_size]
        self.queue = self.queue[self.batch_size:]
        
        futures = []
        for domain in batch:
            future = self.explorer.executor.submit(
                self.check_domain_async, domain)
            futures.append(future)
        
        # Wait for results
        for future in as_completed(futures):
            try:
                result = future.result(timeout=10)
                if result:
                    self.results.append(result)
            except Exception as e:
                print(f"Error checking domain: {e}")
        
        return self.results
    
    def check_domain_async(self, domain):
        """Async domain check wrapper"""
        try:
            # Check DNS
            if self.explorer.check_dns(domain):
                # Check HTTP
                http_works, site_type = self.explorer.check_http(domain)
                if http_works:
                    return {
                        'domain': domain,
                        'type': site_type,
                        'timestamp': datetime.now().isoformat()
                    }
        except Exception as e:
            print(f"Error checking {domain}: {e}")
        return None


class PatternLearner:
    """ML-based pattern optimization using scikit-learn"""
    
    def __init__(self):
        self.enabled = SKLEARN_AVAILABLE
        if not self.enabled:
            return
        
        self.vectorizer = TfidfVectorizer(
            analyzer='char',
            ngram_range=(1, 3),
            max_features=500
        )
        self.classifier = RandomForestClassifier(
            n_estimators=50,
            max_depth=10,
            random_state=42
        )
        self.training_data = []
        self.is_trained = False
        self.pattern_classes = []
    
    def add_training_sample(self, domain: str, pattern: str):
        """Add a successful discovery to training data"""
        if not self.enabled:
            return
        
        self.training_data.append({
            'domain': domain,
            'pattern': pattern
        })
    
    def train_on_history(self, discoveries: List[Dict]):
        """Train model on successful discoveries"""
        if not self.enabled or len(discoveries) < 10:
            return False
        
        try:
            domains = [d['domain'] for d in discoveries]
            patterns = [d['pattern'] for d in discoveries]
            
            # Store pattern classes
            self.pattern_classes = list(set(patterns))
            
            # Vectorize domains
            X = self.vectorizer.fit_transform(domains)
            
            # Train classifier
            self.classifier.fit(X, patterns)
            self.is_trained = True
            
            return True
        except Exception as e:
            print(f"Error training pattern learner: {e}")
            return False
    
    def predict_pattern_probability(self, domain: str) -> Dict[str, float]:
        """Predict which patterns are likely to work for a domain"""
        if not self.enabled or not self.is_trained:
            return {}
        
        try:
            X = self.vectorizer.transform([domain])
            probs = self.classifier.predict_proba(X)[0]
            
            return {
                pattern: float(prob)
                for pattern, prob in zip(self.classifier.classes_, probs)
            }
        except Exception as e:
            print(f"Error predicting pattern: {e}")
            return {}
    
    def suggest_best_pattern(self, domain: str) -> str:
        """Suggest the most likely successful pattern for a domain"""
        if not self.enabled or not self.is_trained:
            return None
        
        probs = self.predict_pattern_probability(domain)
        if not probs:
            return None
        
        return max(probs.items(), key=lambda x: x[1])[0]
    
    def get_pattern_weights(self) -> Dict[str, float]:
        """Get optimized weights for each pattern based on training"""
        if not self.enabled or not self.is_trained:
            return {}
        
        try:
            # Get feature importances
            importances = self.classifier.feature_importances_
            
            # Calculate weights per pattern
            weights = {}
            for pattern in self.pattern_classes:
                pattern_mask = (np.array(self.classifier.classes_) == pattern)
                if pattern_mask.any():
                    weights[pattern] = float(np.mean(importances))
            
            # Normalize weights
            total = sum(weights.values())
            if total > 0:
                weights = {k: v/total for k, v in weights.items()}
            
            return weights
        except Exception as e:
            print(f"Error calculating pattern weights: {e}")
            return {}
    
    def retrain_incremental(self):
        """Retrain model with accumulated training data"""
        if not self.enabled or len(self.training_data) < 10:
            return False
        
        return self.train_on_history(self.training_data)


class ScreenshotCapture:
    """Capture website screenshots using Selenium"""
    
    def __init__(self):
        self.enabled = SELENIUM_AVAILABLE and PIL_AVAILABLE
        self.driver = None
        self.screenshot_cache = {}
        
    def initialize_driver(self):
        """Initialize headless Chrome driver"""
        if not self.enabled:
            return False
        
        try:
            chrome_options = Options()
            chrome_options.add_argument('--headless')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--window-size=1920,1080')
            chrome_options.add_argument('--disable-blink-features=AutomationControlled')
            chrome_options.add_experimental_option('excludeSwitches', ['enable-logging'])
            
            self.driver = webdriver.Chrome(options=chrome_options)
            self.driver.set_page_load_timeout(10)
            return True
        except Exception as e:
            print(f"Failed to initialize Chrome driver: {e}")
            self.enabled = False
            return False
    
    def capture_screenshot(self, domain: str, width=1920, height=1080) -> ImageTk.PhotoImage:
        """Capture screenshot of a domain and return as PhotoImage"""
        if not self.enabled:
            return None
        
        # Check cache
        if domain in self.screenshot_cache:
            return self.screenshot_cache[domain]
        
        try:
            # Initialize driver if needed
            if not self.driver:
                if not self.initialize_driver():
                    return None
            
            # Load page
            url = f'https://{domain}'
            self.driver.get(url)
            time.sleep(2)  # Wait for page load
            
            # Take screenshot
            screenshot_bytes = self.driver.get_screenshot_as_png()
            
            # Process image
            image = Image.open(io.BytesIO(screenshot_bytes))
            image = image.resize((width, height), Image.Resampling.LANCZOS)
            
            # Convert to PhotoImage
            photo = ImageTk.PhotoImage(image)
            
            # Cache it
            self.screenshot_cache[domain] = photo
            
            return photo
        
        except TimeoutException:
            print(f"Timeout loading {domain}")
            return None
        except Exception as e:
            print(f"Error capturing screenshot for {domain}: {e}")
            return None
    
    def cleanup(self):
        """Close the driver"""
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass
            self.driver = None


class LinguisticAnnealingExplorer:
    """
    Adaptive website explorer that starts with random generation
    and learns linguistic patterns that lead to real domains.
    """
    
    def __init__(self, gui_callback=None, target_sites=10):
        self.attempts = 0
        self.dns_successes = 0
        self.http_successes = 0
        self.success_history = []
        self.failure_streaks = defaultdict(int)
        self.gui_callback = gui_callback
        self.running = False
        self.paused = False
        self.target_sites = target_sites
        self.collected_sites = []
        self.collection_lock = threading.Lock()  # Thread safety for collection
        
        # Performance improvements
        self.connection_manager = ConnectionManager()
        self.filter_rules = FilterRules()
        self.dns_cache_hits = 0
        
        # Database for discoveries
        self.database = DiscoveryDatabase()
        
        # Multi-threading
        self.executor = ThreadPoolExecutor(max_workers=3)
        self.batch_mode = False
        
        # ML Pattern Learning
        self.pattern_learner = PatternLearner()
        self.ml_optimization_enabled = False
        self.ml_trained = False
        
        # Load dictionary of common English words
        self.dictionary = self._load_dictionary()
        
        # Generation patterns with adaptive weights
        self.patterns = [
            {'name': 'random_alnum', 'weight': 0.15, 'func': self.gen_random_alnum},
            {'name': 'syllable_pattern', 'weight': 0.12, 'func': self.gen_syllable_pattern},
            {'name': 'word_number', 'weight': 0.12, 'func': self.gen_word_number},
            {'name': 'two_words', 'weight': 0.10, 'func': self.gen_two_words},
            {'name': 'word_mashup', 'weight': 0.08, 'func': self.gen_word_mashup},
            {'name': 'reverse_domain', 'weight': 0.07, 'func': self.gen_reverse_domain},
            {'name': 'acronym_style', 'weight': 0.06, 'func': self.gen_acronym},
            {'name': 'consonant_cluster', 'weight': 0.06, 'func': self.gen_consonant_cluster},
            {'name': 'phonetic_hash', 'weight': 0.05, 'func': self.gen_phonetic_hash},
            {'name': 'brand_style', 'weight': 0.05, 'func': self.gen_brand_style},
            {'name': 'tech_term', 'weight': 0.04, 'func': self.gen_tech_term},
            {'name': 'prefix_suffix', 'weight': 0.03, 'func': self.gen_prefix_suffix},
            {'name': 'vowel_pattern', 'weight': 0.03, 'func': self.gen_vowel_pattern},
            {'name': 'triple_word', 'weight': 0.02, 'func': self.gen_triple_word},
            {'name': 'numeric_insertion', 'weight': 0.02, 'func': self.gen_numeric_insertion}
        ]
        
        # TLD weights (based on real-world distribution)
        self.tlds = ['.com', '.net', '.org', '.io', '.co', '.app', '.xyz', '.online']
        self.tld_weights = [0.50, 0.15, 0.10, 0.08, 0.05, 0.04, 0.04, 0.04]
        
        # Track which patterns work best
        self.pattern_stats = {p['name']: {'attempts': 0, 'successes': 0} for p in self.patterns}
        
        # For dynamic length adjustment
        self.current_base = None
        self.failures_at_current_length = 0
        
        # Current status
        self.current_domain = ""
        self.current_pattern = ""
        
        # Blacklisted domains to skip
        self.blacklist = ['sedo.com']
        
    def _load_dictionary(self) -> List[str]:
        """Load a basic dictionary of common words"""
        common_words = [
            'app', 'web', 'net', 'tech', 'digital', 'online', 'smart', 'quick', 'fast',
            'easy', 'simple', 'pro', 'hub', 'zone', 'world', 'global', 'my', 'the',
            'blue', 'red', 'green', 'black', 'white', 'gold', 'silver', 'star', 'sun', 'moon',
            'cat', 'dog', 'fox', 'bear', 'lion', 'tiger', 'eagle', 'wolf', 'bird', 'fish',
            'coffee', 'food', 'pizza', 'burger', 'tea', 'juice', 'shop', 'store', 'market',
            'book', 'read', 'write', 'code', 'dev', 'data', 'cloud', 'server', 'host',
            'game', 'play', 'fun', 'cool', 'super', 'mega', 'ultra', 'max', 'plus', 'prime',
            'home', 'house', 'life', 'live', 'love', 'happy', 'best', 'top', 'new', 'old',
            'first', 'last', 'big', 'small', 'great', 'good', 'bad', 'hot', 'cold', 'warm',
            'fire', 'water', 'earth', 'wind', 'sky', 'sea', 'ocean', 'river', 'lake', 'mountain',
            'health', 'fit', 'gym', 'sport', 'run', 'walk', 'bike', 'car', 'auto', 'drive',
            'music', 'song', 'band', 'radio', 'tv', 'film', 'movie', 'photo', 'pic', 'video',
            'news', 'blog', 'post', 'share', 'link', 'click', 'view', 'watch', 'see', 'look',
            'buy', 'sell', 'trade', 'deal', 'sale', 'price', 'pay', 'money', 'cash', 'gold',
            'time', 'day', 'night', 'year', 'hour', 'minute', 'now', 'today', 'future', 'past',
        ]
        return common_words
    
    def gen_random_alnum(self) -> str:
        """Generate pure random alphanumeric string"""
        length = random.randint(5, 12)
        return ''.join(random.choices('abcdefghijklmnopqrstuvwxyz0123456789', k=length))
    
    def gen_syllable_pattern(self) -> str:
        """Generate linguistically-structured random string (CV, CVC patterns)"""
        vowels = 'aeiou'
        consonants = 'bcdfghjklmnpqrstvwxyz'
        patterns = ['CVC', 'CV', 'VCV', 'CVCV', 'VCVC', 'CVCVC']
        pattern = random.choice(patterns)
        
        result = ''
        for char in pattern:
            if char == 'C':
                result += random.choice(consonants)
            else:
                result += random.choice(vowels)
        
        if random.random() > 0.3:
            digits = random.randint(1, 3)
            result += str(random.randint(10**(digits-1), 10**digits - 1))
        
        return result
    
    def gen_word_number(self) -> str:
        """Most common real pattern: word + numbers"""
        word = random.choice(self.dictionary)
        
        if random.random() > 0.6:
            numbers = str(random.randint(1990, 2025))
        elif random.random() > 0.5:
            numbers = str(random.randint(1, 99))
        else:
            numbers = str(random.randint(100, 999))
        
        return word + numbers
    
    def gen_two_words(self) -> str:
        """Second most common: word1 + word2"""
        word1 = random.choice(self.dictionary)
        word2 = random.choice(self.dictionary)
        separator = random.choice(['', '', '', '', '-'])
        return word1 + separator + word2
    
    def gen_word_mashup(self) -> str:
        """Portmanteau: combine parts of two words"""
        word1 = random.choice(self.dictionary)
        word2 = random.choice(self.dictionary)
        
        split_point1 = random.randint(2, min(4, len(word1)))
        split_point2 = random.randint(2, min(4, len(word2)))
        
        part1 = word1[:split_point1]
        part2 = word2[-split_point2:]
        
        return part1 + part2
    
    def gen_reverse_domain(self) -> str:
        """Reverse word order or character patterns"""
        word = random.choice(self.dictionary)
        if random.random() > 0.5:
            return word[::-1]
        else:
            word2 = random.choice(self.dictionary)
            return word2 + word
    
    def gen_acronym(self) -> str:
        """Generate acronym-style domains (IBM, CNN pattern)"""
        length = random.randint(2, 5)
        acronym = ''.join(random.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ') for _ in range(length))
        if random.random() > 0.5:
            acronym += str(random.randint(1, 99))
        return acronym.lower()
    
    def gen_consonant_cluster(self) -> str:
        """Create words with heavy consonant clustering"""
        consonants = 'bcdfghjklmnpqrstvwxyz'
        vowels = 'aeiou'
        result = ''
        length = random.randint(4, 8)
        for i in range(length):
            if i % 3 == 1:
                result += random.choice(vowels)
            else:
                result += random.choice(consonants)
        return result
    
    def gen_phonetic_hash(self) -> str:
        """Generate phonetically-inspired hash patterns"""
        phonemes = ['sh', 'ch', 'th', 'ph', 'qu', 'tr', 'br', 'gr', 'cr', 'pr', 'fr', 'dr']
        vowels = 'aeiou'
        result = random.choice(phonemes)
        for _ in range(random.randint(1, 3)):
            result += random.choice(vowels)
            if random.random() > 0.5:
                result += random.choice(phonemes)
        if random.random() > 0.4:
            result += str(random.randint(1, 999))
        return result
    
    def gen_brand_style(self) -> str:
        """Generate brand-like names (Spotify, Netflix pattern)"""
        prefixes = ['my', 'get', 'go', 'we', 'the', 'pro', 'ultra', 'mega', 'super', 'neo', 'meta', 'next', 'true', 'real']
        suffixes = ['ly', 'fy', 'io', 'sy', 'zo', 'ify', 'ize', 'hub', 'lab', 'box', 'hq', 'base', 'zone', 'spot']
        word = random.choice(self.dictionary)
        
        style = random.randint(1, 3)
        if style == 1:
            return random.choice(prefixes) + word
        elif style == 2:
            return word + random.choice(suffixes)
        else:
            return word[:random.randint(3, len(word))] + random.choice(suffixes)
    
    def gen_tech_term(self) -> str:
        """Generate tech-inspired terms"""
        tech_prefixes = ['byte', 'bit', 'data', 'code', 'cloud', 'net', 'web', 'tech', 'digi', 'cyber', 'info', 'app', 'dev']
        tech_suffixes = ['hub', 'lab', 'link', 'sync', 'stack', 'base', 'node', 'core', 'flow', 'wave', 'stream', 'port']
        
        if random.random() > 0.5:
            return random.choice(tech_prefixes) + random.choice(tech_suffixes)
        else:
            return random.choice(tech_prefixes) + str(random.randint(1, 365))
    
    def gen_prefix_suffix(self) -> str:
        """Common prefix and suffix combinations"""
        prefixes = ['e', 'i', 'u', 'my', 'go', 'get', 'the', 'pro', 'ex', 're', 'un', 'in', 'de']
        suffixes = ['er', 'ly', 'ed', 'ing', 'tion', 'able', 'ment', 'ness', 'ful', 'less', 'ist', 'ize']
        word = random.choice(self.dictionary)
        
        result = word
        if random.random() > 0.5:
            result = random.choice(prefixes) + result
        if random.random() > 0.5:
            result = result + random.choice(suffixes)
        return result
    
    def gen_vowel_pattern(self) -> str:
        """Create vowel-heavy patterns (like 'aeiou' brands)"""
        vowels = 'aeiou'
        consonants = 'bcdfghjklmnpqrstvwxyz'
        result = ''
        for _ in range(random.randint(4, 7)):
            if random.random() > 0.4:
                result += random.choice(vowels)
            else:
                result += random.choice(consonants)
        return result
    
    def gen_triple_word(self) -> str:
        """Three words combined"""
        words = [random.choice(self.dictionary) for _ in range(3)]
        separator = random.choice(['', '', '', '-'])
        return separator.join(words)
    
    def gen_numeric_insertion(self) -> str:
        """Insert numbers within words"""
        word = random.choice(self.dictionary)
        if len(word) > 3:
            pos = random.randint(1, len(word)-1)
            num = str(random.randint(0, 9))
            return word[:pos] + num + word[pos:]
        return word + str(random.randint(10, 99))
    
    def dynamic_length_adjustment(self, base_string: str) -> str:
        """Intelligently reduce string length after failures"""
        if self.failures_at_current_length > 30:
            if base_string and base_string[-1].isdigit():
                while base_string and base_string[-1].isdigit():
                    base_string = base_string[:-1]
            elif '-' in base_string:
                parts = base_string.split('-')
                base_string = '-'.join(parts[:-1])
            elif len(base_string) > 3:
                base_string = base_string[:-1]
            
            self.failures_at_current_length = 0
        
        if len(base_string) > 2 and random.random() > 0.3:
            mutation_point = random.randint(0, min(2, len(base_string)-1))
            mutation_char = random.choice('abcdefghijklmnopqrstuvwxyz')
            base_string = (base_string[:mutation_point] + 
                          mutation_char + 
                          base_string[mutation_point+1:])
        
        return base_string
    
    def adaptive_weight_adjustment(self):
        """Increase weight of successful patterns"""
        if not self.success_history:
            return
        
        recent = self.success_history[-10:] if len(self.success_history) > 10 else self.success_history
        
        for success in recent:
            pattern_name = success['pattern']
            for p in self.patterns:
                if p['name'] == pattern_name:
                    p['weight'] *= 1.15
        
        total_weight = sum(p['weight'] for p in self.patterns)
        for p in self.patterns:
            p['weight'] /= total_weight
        
        for p in self.patterns:
            if p['weight'] > 0.6:
                p['weight'] = 0.6
            if p['weight'] < 0.05:
                p['weight'] = 0.05
        
        total_weight = sum(p['weight'] for p in self.patterns)
        for p in self.patterns:
            p['weight'] /= total_weight
    
    def generate_candidate(self) -> tuple:
        """Generate a candidate domain using adaptive patterns"""
        self.attempts += 1
        
        if self.attempts % 100 == 0:
            self.adaptive_weight_adjustment()
        
        # Use ML pattern optimization if trained and enabled
        if self.ml_optimization_enabled and self.pattern_learner.is_trained:
            # Generate candidate base
            patterns = self.patterns
            weights = [p['weight'] for p in patterns]
            chosen_pattern = random.choices(patterns, weights=weights, k=1)[0]
            
            candidate = chosen_pattern['func']()
            tld = random.choices(self.tlds, self.tld_weights, k=1)[0]
            test_domain = candidate.lower() + tld
            
            # Get ML suggestion
            ml_suggestion = self.pattern_learner.suggest_best_pattern(test_domain)
            
            # If ML suggests a different pattern with high confidence, use it
            if ml_suggestion and ml_suggestion != chosen_pattern['name']:
                probs = self.pattern_learner.predict_pattern_probability(test_domain)
                if ml_suggestion in probs and probs[ml_suggestion] > 0.6:
                    # Find and use the ML-suggested pattern
                    for p in patterns:
                        if p['name'] == ml_suggestion:
                            chosen_pattern = p
                            candidate = p['func']()
                            break
        else:
            patterns = self.patterns
            weights = [p['weight'] for p in patterns]
            chosen_pattern = random.choices(patterns, weights=weights, k=1)[0]
            candidate = chosen_pattern['func']()
        
        self.pattern_stats[chosen_pattern['name']]['attempts'] += 1
        
        if self.current_base and random.random() > 0.7:
            candidate = self.dynamic_length_adjustment(candidate)
        
        self.current_base = candidate
        tld = random.choices(self.tlds, self.tld_weights, k=1)[0]
        domain = candidate.lower() + tld
        
        return domain, chosen_pattern['name']
    
    def check_dns(self, domain: str) -> bool:
        """Check if domain exists via DNS lookup with caching"""
        ip, was_cached = cached_dns_lookup(domain)
        if was_cached:
            self.dns_cache_hits += 1
        return ip is not None
    
    def check_http(self, domain: str) -> tuple:
        """Check if domain has a working HTTP server"""
        try:
            url = f'http://{domain}'
            headers = {'User-Agent': 'Mozilla/5.0'}
            
            response = self.connection_manager.get(url, timeout=5, headers=headers)
            
            # Handle both requests and urllib response objects
            if REQUESTS_AVAILABLE and hasattr(response, 'status_code'):
                status = response.status_code
                final_url = response.url
                content = response.text[:5000].lower()
            else:
                # urllib response
                status = response.getcode()
                final_url = response.geturl()  # Get final URL after redirects
                content = response.read(5000).decode('utf-8', errors='ignore').lower()
                response.close()
            
            # Check if redirected to known domain parking/sale services
            parking_domains = [
                'godaddy.com',
                'sedo.com',
                'afternic.com',
                'dan.com',
                'parkingcrew.com',
                'bodis.com',
                'sedoparking.com',
                'parkweb.com',
                'domainactive.com',
                'above.com'
            ]
            
            # Check for redirect to parking service
            for parking_domain in parking_domains:
                if parking_domain in final_url.lower():
                    return True, 'parked/for-sale'
            
            # Enhanced keyword detection for domain sale pages
            sale_keywords = [
                'for sale',
                'domain for sale',
                'buy this domain',
                'purchase this domain',
                'domain is for sale',
                'this domain may be for sale',
                'buy now',
                'make an offer',
                'domain parking',
                'parked domain',
                'domain name is for sale',
                'inquire about this domain',
                'domain name for sale',
                'premium domain',
                'afternic',
                'sedoparking',
                'parkingcrew',
                'hugedomains'
            ]
            
            # Check content for sale keywords
            for keyword in sale_keywords:
                if keyword in content:
                    return True, 'parked/for-sale'
            
            # If no parking indicators found and status is 200
            if status == 200:
                site_type = 'active'
            else:
                site_type = 'unknown'
            
            return True, site_type
        except Exception as e:
            # Handle both requests and urllib exceptions
            error_str = str(e).lower()
            if '403' in error_str or 'forbidden' in error_str:
                return True, 'blocked/forbidden'
            elif '404' in error_str:
                return True, '404-page'
            elif 'http' in error_str and any(c.isdigit() for c in error_str):
                # Try to extract error code
                import re
                match = re.search(r'(\d{3})', error_str)
                if match:
                    return True, f'http-error-{match.group(1)}'
            return False, 'no-http'
    
    def stop(self):
        """Stop the exploration"""
        self.running = False
    
    def pause(self):
        """Pause the exploration"""
        self.paused = True
    
    def resume(self):
        """Resume the exploration"""
        self.paused = False
    
    def explore_step(self):
        """Perform one exploration step (for GUI integration)"""
        if not self.running or self.paused:
            return None
        
        # Generate candidate
        domain, pattern_used = self.generate_candidate()
        self.current_domain = domain
        self.current_pattern = pattern_used
        
        # Check if domain is blacklisted
        if any(blacklisted in domain for blacklisted in self.blacklist):
            return None
        
        # Check custom filter rules
        if self.filter_rules.should_skip(domain):
            return None
        
        # Notify GUI of current attempt
        if self.gui_callback:
            self.gui_callback('attempt', {
                'domain': domain,
                'pattern': pattern_used,
                'attempts': self.attempts
            })
        
        # Check DNS
        if self.check_dns(domain):
            self.dns_successes += 1
            self.failures_at_current_length = 0
            
            # Check HTTP
            http_works, site_type = self.check_http(domain)
            
            if http_works:
                self.http_successes += 1
                
                # Record success
                success_info = {
                    'domain': domain,
                    'pattern': pattern_used,
                    'type': site_type,
                    'timestamp': datetime.now().isoformat(),
                    'attempt': self.attempts,
                    'http_status': 200,
                    'tld': domain.split('.')[-1] if '.' in domain else '',
                    'has_ssl': 0,
                    'content_length': 0,
                    'content_hash': ''
                }
                self.success_history.append(success_info)
                self.pattern_stats[pattern_used]['successes'] += 1
                
                # Add to ML training data
                if self.pattern_learner.enabled:
                    self.pattern_learner.add_training_sample(domain, pattern_used)
                
                # Log to file
                self._log_success(success_info)
                
                # Save to database
                self.database.add_discovery(success_info)
                
                # Thread-safe collection with lock
                with self.collection_lock:
                    # Check if target already reached before adding (prevent race condition)
                    if len(self.collected_sites) < self.target_sites:
                        # Add to collected sites
                        self.collected_sites.append(success_info)
                        collected = len(self.collected_sites)
                        target = self.target_sites
                        
                        # Notify GUI of success
                        if self.gui_callback:
                            self.gui_callback('success', success_info)
                        
                        # Check if target reached after adding
                        if collected >= target:
                            if self.gui_callback:
                                self.gui_callback('target_reached', self.collected_sites)
                            self.running = False
                
                return success_info
        else:
            self.failures_at_current_length += 1
        
        # Update GUI with stats more frequently
        if self.gui_callback and self.attempts % 2 == 0:
            self.gui_callback('stats', self.get_stats())
        
        return None
    
    def get_stats(self) -> Dict:
        """Get current statistics"""
        dns_rate = (self.dns_successes / self.attempts * 100) if self.attempts > 0 else 0
        http_rate = (self.http_successes / self.attempts * 100) if self.attempts > 0 else 0
        
        return {
            'attempts': self.attempts,
            'dns_successes': self.dns_successes,
            'http_successes': self.http_successes,
            'dns_rate': dns_rate,
            'http_rate': http_rate,
            'failure_streak': self.failures_at_current_length,
            'patterns': self.patterns,
            'pattern_stats': self.pattern_stats,
            'current_domain': self.current_domain,
            'current_pattern': self.current_pattern
        }
    
    def _log_success(self, success_info: Dict):
        """Log successful find to JSON file"""
        try:
            try:
                with open('website_discoveries.json', 'r') as f:
                    log = json.load(f)
            except FileNotFoundError:
                log = []
            
            log.append(success_info)
            
            with open('website_discoveries.json', 'w') as f:
                json.dump(log, f, indent=2)
        except Exception as e:
            print(f"Warning: Could not log to file: {e}")
    
    def reset_collection(self):
        """Reset collected sites for new batch"""
        self.collected_sites = []
        self.http_successes = 0
    
    def cleanup(self):
        """Cleanup resources"""
        self.connection_manager.close()
        if hasattr(self, 'executor'):
            self.executor.shutdown(wait=False)
    
    def train_ml_model(self) -> bool:
        """Train ML pattern learner on historical data"""
        if not self.pattern_learner.enabled:
            return False
        
        # Use success history or database discoveries
        training_data = self.success_history if self.success_history else []
        
        # Also load from database
        try:
            db_stats = self.database.get_statistics()
            if 'total_discoveries' in db_stats and db_stats['total_discoveries'] > 0:
                # Get all discoveries from database
                with self.database.get_connection() as conn:
                    cursor = conn.execute('SELECT domain, pattern FROM discoveries LIMIT 1000')
                    rows = cursor.fetchall()
                    for row in rows:
                        if len(row) >= 2:
                            training_data.append({'domain': row[0], 'pattern': row[1]})
        except Exception as e:
            print(f"Error loading DB data: {e}")
        
        if len(training_data) >= 10:
            success = self.pattern_learner.train_on_history(training_data)
            if success:
                self.ml_trained = True
                self.ml_optimization_enabled = True
            return success
        
        return False
    
    def get_ml_stats(self) -> Dict:
        """Get ML pattern learning statistics"""
        stats = {
            'enabled': self.pattern_learner.enabled,
            'trained': self.ml_trained,
            'optimization_active': self.ml_optimization_enabled,
            'training_samples': len(self.pattern_learner.training_data)
        }
        
        if self.ml_trained:
            stats['pattern_weights'] = self.pattern_learner.get_pattern_weights()
        
        return stats
    
    def toggle_ml_optimization(self, enabled: bool):
        """Enable or disable ML optimization"""
        if self.pattern_learner.enabled and self.ml_trained:
            self.ml_optimization_enabled = enabled
            return True
        return False
    
    def get_pattern_regex(self, pattern_name: str) -> str:
        """Generate regex pattern for filtering"""
        patterns = {
            'brand_style': r'^[a-z]{3,8}\d{0,3}$',
            'tech_term': r'^(app|web|tech|data|cloud|net|code|dev|byte|bit|digi|cyber|info).*',
            'word_number': r'^[a-z]{3,}\d{2,4}$',
            'syllable_pattern': r'^([bcdfghjklmnpqrstvwxyz][aeiou]){2,4}\d*$',
            'two_words': r'^[a-z]{3,}[-]?[a-z]{3,}$',
            'acronym_style': r'^[a-z]{2,5}\d{0,2}$',
        }
        return patterns.get(pattern_name, r'.*')


class ExplorerGUI:
    """GUI for the Website Explorer - Modern Aero Frutiger Design"""
    
    # True Aero Frutiger Color Scheme
    COLORS = {
        'bg_primary': '#E6EDF5',      # Light airy blue-gray
        'bg_secondary': '#F5FAFD',     # Very transparent white with blue tint (95% opacity)
        'bg_panel': 'white',           # Pure white for panel background (will be semi-transparent via opacity)
        'glass_overlay': '#F0F7FC',    # Very transparent overlay
        'accent_blue': '#4A9EFF',      # Windows 7 blue
        'accent_glow': '#6BB6FF',      # Lighter glow blue
        'accent_teal': '#3FB8E8',      # Soft cyan
        'accent_green': '#6FCF97',     # Soft green
        'text_primary': '#1A2332',     # Dark slate for text
        'text_secondary': '#5F6B7A',   # Medium gray
        'border_light': '#D0D8E4',     # Light border
        'border_glow': '#A8C5E8',      # Glowing border
        'success': '#5EC269',          # Fresh green
        'fail': '#E85D75',             # Soft red
        'warning': '#F5A524',          # Amber
        'shadow_soft': '#E0E6EE',      # Very light shadow
        'shadow_medium': '#D5DBE3',    # Medium shadow
        'highlight': '#FFFFFF',        # White highlight overlay
        'gradient_start': '#FFFFFF',   # Gradient top
        'gradient_end': '#F0F4F9',     # Gradient bottom
    }
    
    @staticmethod
    def add_rounded_corners(widget, radius=10):
        """Add visual rounded corner effect to widget using borders"""
        widget.config(relief=tk.FLAT, borderwidth=0)
    
    def __init__(self, root):
        self.root = root
        self.root.title("🌐 Random Web")
        
        # Set window icon behavior
        try:
            self.root.iconbitmap(default='')
        except:
            pass
        
        # Load background image and set it
        try:
            from PIL import Image, ImageTk
            screen_width = root.winfo_screenwidth()
            screen_height = root.winfo_screenheight()
            
            bg_image = Image.open('windows_xp_original-t2.jpg')
            # Upscale by 1.2x
            new_width = int(screen_width * 1.2)
            new_height = int(screen_height * 1.2)
            bg_image = bg_image.resize((new_width, new_height), Image.Resampling.LANCZOS)
            self.bg_photo = ImageTk.PhotoImage(bg_image)
            
            self.bg_label = tk.Label(root, image=self.bg_photo)
            self.bg_label.image = self.bg_photo
            self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)
            print("Background image loaded")
        except Exception as e:
            print(f"Could not load background: {e}")
            root.configure(bg='#5890D9')  # XP blue fallback
        
        # NOW make fullscreen
        self.root.attributes('-fullscreen', True)
        self.root.bind('<F11>', lambda e: self.root.attributes('-fullscreen', not self.root.attributes('-fullscreen')))
        self.root.bind('<Escape>', lambda e: self.root.attributes('-fullscreen', False))
        
        # Configure custom fonts
        self.fonts = {
            'title': tkfont.Font(family='Segoe UI', size=14, weight='bold'),
            'heading': tkfont.Font(family='Segoe UI', size=10, weight='bold'),
            'body': tkfont.Font(family='Segoe UI', size=9),
            'mono': tkfont.Font(family='Consolas', size=9),
        }
        
        # Explorer instance
        self.target_sites_var = tk.IntVar(value=5)
        self.explorer = LinguisticAnnealingExplorer(gui_callback=self.on_explorer_event, target_sites=5)
        self.explorer_thread = None
        self.start_time = None
        self.results_window = None
        self.favorites = []  # Store favorite sites
        
        # Screenshot capture
        self.screenshot_capture = ScreenshotCapture()
        
        # Initialize variables that are needed before UI creation
        self.speed_var = tk.StringVar(value="0.1")
        
        # Advanced filter variables
        self.tld_vars = {}
        self.blocked_keywords_text = None
        
        # Animation state
        self.pulse_state = 0
        
        # Configure modern styles
        self.configure_styles()
        
        # Setup keyboard shortcuts
        self.setup_keyboard_shortcuts()
        
        # Load previous session
        self.load_session()
        
        # Create main container - simple!
        main_container = tk.Frame(root, bg=self.COLORS['bg_primary'])
        main_container.pack(fill=tk.BOTH, expand=True, padx=15, pady=15)
        
        # NOW lower background image so it's behind everything
        if hasattr(self, 'bg_label'):
            self.bg_label.lower()
        
        # Help button in top-right corner
        help_btn = tk.Button(main_container,
                            text="❔",
                            command=self.show_help_dialog,
                            bg=self.COLORS['accent_blue'],
                            fg='white',
                            font=('Segoe UI', 14, 'bold'),
                            relief=tk.FLAT,
                            cursor='hand2',
                            width=3,
                            height=1)
        help_btn.place(relx=1.0, rely=0, anchor='ne')
        self.add_button_hover_effect(help_btn, self.COLORS['accent_blue'], self.COLORS['accent_glow'])
        
        # Top section - controls and compact stats in one row
        top_row = tk.Frame(main_container, bg=self.COLORS['bg_primary'])
        top_row.pack(fill=tk.X, pady=(0, 5))
        
        self.create_control_panel(top_row)
        self.create_compact_inline_stats(top_row)
        self.create_preview_panel(top_row)
        self.create_filter_panel(top_row)
        
        # Bottom section - four columns (patterns, activity, discoveries, favorites)
        bottom_container = tk.Frame(main_container, bg=self.COLORS['bg_primary'])
        bottom_container.pack(fill=tk.BOTH, expand=True, pady=(5, 0))
        
        # Patterns (left, narrow)
        left_panel = tk.Frame(bottom_container, bg=self.COLORS['bg_primary'])
        left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=False, padx=(0, 6), ipadx=8)
        
        # Activity log (middle-left)
        middle_left_panel = tk.Frame(bottom_container, bg=self.COLORS['bg_primary'])
        middle_left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 6))
        
        # Discoveries (middle-right)
        middle_right_panel = tk.Frame(bottom_container, bg=self.COLORS['bg_primary'])
        middle_right_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 6))
        
        # Favorites (right, narrow)
        right_panel = tk.Frame(bottom_container, bg=self.COLORS['bg_primary'])
        right_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=False, ipadx=8)
        
        self.create_pattern_panel(left_panel)
        self.create_ml_learning_panel(left_panel)
        self.create_activity_log(middle_left_panel)
        self.create_discoveries_panel(middle_right_panel)
        self.create_favorites_panel(right_panel)
        
        # Update favorites display if session was loaded
        if self.favorites:
            self.update_favorites_display()
            self.update_saves_display()  # Update saves panel too
        
        # Setup autosave after all UI elements are created
        self.setup_autosave()
        
        # Start periodic updates
        self.update_display()
        self.animate_pulse()
    
    def configure_styles(self):
        """Configure modern ttk styles"""
        style = ttk.Style()
        style.theme_use('clam')
        
        # Configure button style
        style.configure('Accent.TButton',
                       background=self.COLORS['accent_blue'],
                       foreground='white',
                       borderwidth=0,
                       focuscolor='none',
                       padding=(20, 10),
                       font=('Segoe UI', 10, 'bold'))
        
        style.map('Accent.TButton',
                 background=[('active', self.COLORS['accent_teal']),
                           ('pressed', self.COLORS['accent_blue'])])
        
        # Configure label style
        style.configure('Title.TLabel',
                       background=self.COLORS['bg_primary'],
                       foreground=self.COLORS['text_primary'],
                       font=('Segoe UI', 24, 'bold'))
        
        style.configure('Heading.TLabel',
                       background=self.COLORS['bg_panel'],
                       foreground=self.COLORS['text_primary'],
                       font=('Segoe UI', 11, 'bold'))
        
        style.configure('Body.TLabel',
                       background=self.COLORS['bg_panel'],
                       foreground=self.COLORS['text_secondary'],
                       font=('Segoe UI', 10))
    
    def setup_keyboard_shortcuts(self):
        """Setup keyboard shortcuts"""
        # Ctrl+S to start/stop
        self.root.bind('<Control-s>', lambda e: self.toggle_exploration())
        
        # Space to pause/resume
        self.root.bind('<space>', lambda e: self.toggle_pause())
        
        # F5 to start
        self.root.bind('<F5>', lambda e: self.start_exploration() if not self.explorer.running else None)
        
        # Ctrl+Q to quit
        self.root.bind('<Control-q>', lambda e: self.quit_application())
    
    def toggle_exploration(self):
        """Toggle exploration on/off"""
        if self.explorer.running:
            self.stop_exploration()
        else:
            self.start_exploration()
    
    def toggle_pause(self):
        """Toggle pause/resume"""
        if self.explorer.running:
            if self.explorer.paused:
                self.resume_exploration()
            else:
                self.pause_exploration()
    
    def quit_application(self):
        """Quit application with session save"""
        self.save_session()
        if hasattr(self.explorer, 'cleanup'):
            self.explorer.cleanup()
        if hasattr(self, 'screenshot_capture'):
            self.screenshot_capture.cleanup()
        self.root.quit()
    
    def create_glass_panel(self, parent, title):
        """Create a true Aero glass-effect panel with glow"""
        # Outer shadow container
        shadow_container = tk.Frame(parent, bg=self.COLORS['bg_primary'])
        
        # Main glass panel (directly in shadow_container, no glow frame)
        panel = tk.Frame(shadow_container, 
                        bg=self.COLORS['bg_panel'],
                        highlightbackground=self.COLORS['border_light'],
                        highlightthickness=1)
        panel.pack(fill=tk.BOTH, expand=True)
        
        # Title bar with solid color (glass effect)
        title_frame = tk.Frame(panel, bg=self.COLORS['accent_blue'], height=35)
        title_frame.pack(fill=tk.X)
        title_frame.pack_propagate(False)
        
        # Add glossy highlight strip at top
        highlight_strip = tk.Frame(title_frame, bg='#6BB6FF', height=2)
        highlight_strip.pack(fill=tk.X)
        
        # Title text
        title_label = tk.Label(title_frame, text=title,
                              bg=self.COLORS['accent_blue'],
                              fg='white',
                              font=('Segoe UI', 10, 'bold'))
        title_label.pack(side=tk.LEFT, padx=12, pady=6)
        
        # Content frame with subtle gradient
        content = tk.Frame(panel, bg=self.COLORS['bg_panel'])
        content.pack(fill=tk.BOTH, expand=True, padx=15, pady=15)
        
        return shadow_container, content
    
    def create_title_section(self, parent):
        """Create the title header"""
        title_frame = tk.Frame(parent, height=80)
        title_frame.pack(fill=tk.X, pady=(0, 20))
        title_frame.pack_propagate(False)
        
        # Main title with emoji
        title = tk.Label(title_frame, 
                        text="🌐 Website Explorer",
                        fg=self.COLORS['accent_blue'],
                        font=('Segoe UI', 32, 'bold'))
        title.pack(side=tk.LEFT, pady=10)
        
        # Subtitle
        subtitle = tk.Label(title_frame,
                           text="Linguistic Annealing • AI-Powered Discovery",
                           fg=self.COLORS['text_secondary'],
                           font=('Segoe UI', 11))
        subtitle.pack(side=tk.LEFT, padx=20, pady=20)
    
    def create_control_panel(self, parent):
        """Create Aero-style glass buttons with glossy finish"""
        shadow_container, content = self.create_glass_panel(parent, "🎮 Controls")
        shadow_container.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        
        btn_style = {
            'font': ('Segoe UI', 10, 'bold'),
            'relief': tk.FLAT,
            'cursor': 'hand2',
            'borderwidth': 0,
            'padx': 20,
            'pady': 12,
        }
        
        # START button - Aero green with glass effect
        start_outer = tk.Frame(content, bg=self.COLORS['shadow_soft'])
        start_outer.pack(fill=tk.X, pady=(0, 10), padx=2)
        
        self.start_btn = tk.Button(start_outer, text="▶  START",
                                   command=self.start_exploration,
                                   bg='#7FD685',
                                   fg='white',
                                   activebackground='#6FC275',
                                   activeforeground='white',
                                   highlightbackground='#A8E6AE',
                                   **btn_style)
        self.start_btn.pack(fill=tk.X)
        self.add_glass_button_effect(self.start_btn, '#7FD685', '#6FC275', '#5FB365')
        
        # PAUSE button - Aero amber
        pause_outer = tk.Frame(content, bg=self.COLORS['shadow_soft'])
        pause_outer.pack(fill=tk.X, pady=(0, 10), padx=2)
        
        self.pause_btn = tk.Button(pause_outer, text="⏸  PAUSE",
                                   command=self.pause_exploration,
                                   bg='#F5C342',
                                   fg='white',
                                   state=tk.DISABLED,
                                   activebackground='#E5B332',
                                   activeforeground='white',
                                   highlightbackground='#FFD966',
                                   **btn_style)
        self.pause_btn.pack(fill=tk.X)
        self.add_glass_button_effect(self.pause_btn, '#F5C342', '#E5B332', '#D5A322')
        
        # RESUME button - Aero blue
        resume_outer = tk.Frame(content, bg=self.COLORS['shadow_soft'])
        resume_outer.pack(fill=tk.X, pady=(0, 10), padx=2)
        
        self.resume_btn = tk.Button(resume_outer, text="▶  RESUME",
                                    command=self.resume_exploration,
                                    bg='#4A9EFF',
                                    fg='white',
                                    state=tk.DISABLED,
                                    activebackground='#3A8EEF',
                                    activeforeground='white',
                                    highlightbackground='#6BB6FF',
                                    **btn_style)
        self.resume_btn.pack(fill=tk.X)
        self.add_glass_button_effect(self.resume_btn, '#4A9EFF', '#3A8EEF', '#2A7EDF')
        
        # STOP button - Aero red
        stop_outer = tk.Frame(content, bg=self.COLORS['shadow_soft'])
        stop_outer.pack(fill=tk.X, pady=(0, 15), padx=2)
        
        self.stop_btn = tk.Button(stop_outer, text="⏹  STOP",
                                  command=self.stop_exploration,
                                  bg='#E85D75',
                                  fg='white',
                                  state=tk.DISABLED,
                                  activebackground='#D84D65',
                                  activeforeground='white',
                                  highlightbackground='#FF7A95',
                                  **btn_style)
        self.stop_btn.pack(fill=tk.X)
        self.add_glass_button_effect(self.stop_btn, '#E85D75', '#D84D65', '#C83D55')
        
        # Elegant divider with glow
        divider_frame = tk.Frame(content, bg=self.COLORS['bg_panel'])
        divider_frame.pack(fill=tk.X, pady=(5, 15))
        
        tk.Frame(divider_frame, bg=self.COLORS['border_glow'], height=1).pack(fill=tk.X)
        tk.Frame(divider_frame, bg=self.COLORS['highlight'], height=1).pack(fill=tk.X)
        
        # Target sites control
        target_frame = tk.Frame(content, bg=self.COLORS['bg_panel'])
        target_frame.pack(fill=tk.X, pady=(0, 10))
        
        tk.Label(target_frame, text="🎯 Amount of sites:",
                bg=self.COLORS['bg_panel'],
                fg=self.COLORS['text_primary'],
                font=('Segoe UI', 9, 'bold')).pack(pady=(0, 5))
        
        target_spinner = tk.Spinbox(target_frame,
                                   from_=1,
                                   to=100,
                                   textvariable=self.target_sites_var,
                                   width=8,
                                   font=('Segoe UI', 11, 'bold'),
                                   bg=self.COLORS['bg_secondary'],
                                   fg=self.COLORS['accent_blue'],
                                   buttonbackground=self.COLORS['border_light'],
                                   relief=tk.FLAT,
                                   justify='center')
        target_spinner.pack()
        self.target_spinner = target_spinner  # Store reference
        
        # Divider
        divider_frame2 = tk.Frame(content, bg=self.COLORS['bg_panel'])
        divider_frame2.pack(fill=tk.X, pady=(10, 15))
        
        tk.Frame(divider_frame2, bg=self.COLORS['border_glow'], height=1).pack(fill=tk.X)
        tk.Frame(divider_frame2, bg=self.COLORS['highlight'], height=1).pack(fill=tk.X)
        
        # Speed control in glass container
        speed_glass = tk.Frame(content, 
                              bg=self.COLORS['bg_secondary'],
                              highlightbackground=self.COLORS['border_light'],
                              highlightthickness=1)
        speed_glass.pack(fill=tk.X, padx=2)
        
        speed_inner = tk.Frame(speed_glass, bg=self.COLORS['bg_secondary'])
        speed_inner.pack(fill=tk.X, padx=12, pady=12)
        
        tk.Label(speed_inner, text="⚡ Search Speed",
                bg=self.COLORS['bg_secondary'],
                fg=self.COLORS['text_primary'],
                font=('Segoe UI', 9, 'bold')).pack(pady=(0, 8))
        
        # speed_var already initialized in __init__
        speed_combo = ttk.Combobox(speed_inner, textvariable=self.speed_var,
                                   values=["0.05", "0.1", "0.2", "0.5"], 
                                   width=12, font=('Segoe UI', 9), state='readonly')
        speed_combo.pack()
    
    def add_glass_button_effect(self, button, normal, hover, press):
        """Add Aero glass effects to button"""
        def on_enter(e):
            if str(button['state']) != 'disabled':
                button['background'] = hover
                button['relief'] = tk.RAISED
        
        def on_leave(e):
            if str(button['state']) != 'disabled':
                button['background'] = normal
                button['relief'] = tk.RAISED
        
        def on_press(e):
            if str(button['state']) != 'disabled':
                button['background'] = press
                button['relief'] = tk.SUNKEN
        
        def on_release(e):
            if str(button['state']) != 'disabled':
                button['background'] = hover
                button['relief'] = tk.RAISED
        
        button.bind("<Enter>", on_enter)
        button.bind("<Leave>", on_leave)
        button.bind("<Button-1>", on_press)
        button.bind("<ButtonRelease-1>", on_release)
    
    def create_compact_inline_stats(self, parent):
        """Create ultra-compact stats display with favorites below"""
        # Container for stats + favorites with fixed width
        stats_container = tk.Frame(parent, width=190)
        stats_container.pack(side=tk.LEFT, fill=tk.Y, expand=False, padx=(5, 0))
        stats_container.pack_propagate(False)  # Prevent container from expanding
        
        # Stats panel
        panel, content = self.create_glass_panel(stats_container, "📊 Stats")
        panel.pack(fill=tk.X, pady=(0, 5))
        
        # Compact 2-column grid layout for stats
        stats_grid = tk.Frame(content, bg=self.COLORS['bg_panel'])
        stats_grid.pack(fill=tk.X, padx=5, pady=5)
        
        stats_data = [
            ("Attempts", "0", "attempts"),
            ("DNS", "0", "dns"),
            ("Found", "0", "http"),
            ("Streak", "0", "streak"),
            ("Time", "0s", "runtime")
        ]
        
        for i, (title, value, key) in enumerate(stats_data):
            stat_box = tk.Frame(stats_grid, bg=self.COLORS['bg_panel'])
            stat_box.grid(row=i//2, column=i%2, padx=3, pady=2, sticky='w')
            
            tk.Label(stat_box, text=title,
                    bg=self.COLORS['bg_panel'],
                    fg=self.COLORS['text_secondary'],
                    font=('Segoe UI', 6)).pack()
            
            value_label = tk.Label(stat_box, text=value,
                                  bg=self.COLORS['bg_panel'],
                                  fg=self.COLORS['accent_blue'],
                                  font=('Segoe UI', 9, 'bold'))
            value_label.pack()
            
            setattr(self, f'{key}_label', value_label)
        
        # Saves/Favorites panel below stats
        self.create_saves_panel(stats_container)
    
    def create_saves_panel(self, parent):
        """Create sophisticated saves/favorites panel with card layout"""
        panel, content = self.create_glass_panel(parent, "⭐ Saves")
        panel.pack(fill=tk.BOTH, expand=True)
        
        # Scrollable container for save cards
        canvas = tk.Canvas(content,
                          bg=self.COLORS['bg_secondary'],
                          highlightthickness=0,
                          relief=tk.FLAT)
        scrollbar = tk.Scrollbar(content, orient='vertical', command=canvas.yview)
        
        self.saves_frame = tk.Frame(canvas, bg=self.COLORS['bg_secondary'])
        
        self.saves_frame.bind(
            '<Configure>',
            lambda e: canvas.configure(scrollregion=canvas.bbox('all'))
        )
        
        canvas.create_window((0, 0), window=self.saves_frame, anchor='nw')
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Enable mouse wheel scrolling
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), 'units')
        
        def _bind_mousewheel(event):
            canvas.bind_all('<MouseWheel>', _on_mousewheel)
        
        def _unbind_mousewheel(event):
            canvas.unbind_all('<MouseWheel>')
        
        canvas.bind('<Enter>', _bind_mousewheel)
        canvas.bind('<Leave>', _unbind_mousewheel)
        
        # Initial empty message
        self.saves_empty_label = tk.Label(self.saves_frame,
                                         text="No saves yet...\nClick ⭐ on discovered sites",
                                         bg=self.COLORS['bg_secondary'],
                                         fg=self.COLORS['text_secondary'],
                                         font=('Segoe UI', 8),
                                         justify='center')
        self.saves_empty_label.pack(pady=20)
    
    def create_preview_panel(self, parent):
        """Create live preview panel showing AI word generation process"""
        panel, content = self.create_glass_panel(parent, "🔮 Preview")
        panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(10, 0))
        
        # Main preview area with dark background for better visibility
        preview_bg = tk.Frame(content, bg='#1A2332', 
                            highlightbackground=self.COLORS['border_glow'],
                            highlightthickness=1)
        preview_bg.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Container for centered content
        center_container = tk.Frame(preview_bg, bg='#1A2332')
        center_container.place(relx=0.5, rely=0.5, anchor='center')
        
        # Pattern label (what generation method is being used)
        self.preview_pattern_label = tk.Label(center_container,
                                             text="Ready...",
                                             bg='#1A2332',
                                             fg=self.COLORS['accent_teal'],
                                             font=('Segoe UI', 8))
        self.preview_pattern_label.pack(pady=(0, 10))
        
        # Main domain display - large and prominent
        self.preview_domain_label = tk.Label(center_container,
                                            text="waiting to start",
                                            bg='#1A2332',
                                            fg=self.COLORS['accent_glow'],
                                            font=('Consolas', 18, 'bold'))
        self.preview_domain_label.pack(pady=10)
        
        # Word construction breakdown
        breakdown_frame = tk.Frame(center_container, bg='#1A2332')
        breakdown_frame.pack(pady=(10, 0))
        
        self.preview_breakdown_label = tk.Label(breakdown_frame,
                                               text="",
                                               bg='#1A2332',
                                               fg=self.COLORS['text_secondary'],
                                               font=('Segoe UI', 8),
                                               justify='center')
        self.preview_breakdown_label.pack()
    
    def create_pattern_panel(self, parent):
        """Create compact scrollable pattern display"""
        panel, content = self.create_glass_panel(parent, "🎲 Patterns")
        panel.pack(fill=tk.BOTH, expand=True)
        
        # Create scrollable canvas
        canvas = tk.Canvas(content, bg=self.COLORS['bg_panel'], 
                          highlightthickness=0, height=300)
        scrollbar = tk.Scrollbar(content, orient='vertical', command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg=self.COLORS['bg_panel'])
        
        scrollable_frame.bind(
            '<Configure>',
            lambda e: canvas.configure(scrollregion=canvas.bbox('all'))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor='nw')
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Enable mouse wheel scrolling only when hovering over this canvas
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), 'units')
        
        def _bind_mousewheel(event):
            canvas.bind_all('<MouseWheel>', _on_mousewheel)
        
        def _unbind_mousewheel(event):
            canvas.unbind_all('<MouseWheel>')
        
        canvas.bind('<Enter>', _bind_mousewheel)
        canvas.bind('<Leave>', _unbind_mousewheel)
        
        self.pattern_labels = {}
        self.pattern_progress_frames = {}
        
        for i, pattern in enumerate(self.explorer.patterns):
            name = pattern['name'].replace('_', ' ').title()
            
            row = tk.Frame(scrollable_frame, bg=self.COLORS['bg_panel'])
            row.pack(fill=tk.X, pady=2, padx=3)
            
            # Progress bar
            bar_bg = tk.Frame(row, bg=self.COLORS['border_light'], height=16)
            bar_bg.pack(fill=tk.X, pady=0)
            
            bar_fill = tk.Frame(bar_bg, bg=self.COLORS['accent_blue'], height=16)
            bar_fill.place(x=1, y=1, relwidth=pattern['weight'], relheight=1, height=-2)
            self.pattern_progress_frames[pattern['name']] = bar_fill
            
            # Compact label
            info = tk.Frame(row, bg=self.COLORS['bg_panel'])
            info.pack(fill=tk.X)
            
            tk.Label(info, text=name,
                    bg=self.COLORS['bg_panel'],
                    fg=self.COLORS['text_secondary'],
                    font=('Segoe UI', 8),
                    anchor='w').pack(side=tk.LEFT)
            
            pct_label = tk.Label(info, text=f"{pattern['weight']*100:.0f}%",
                                bg=self.COLORS['bg_panel'],
                                fg=self.COLORS['accent_teal'],
                                font=('Segoe UI', 8, 'bold'))
            pct_label.pack(side=tk.RIGHT)
            self.pattern_labels[pattern['name']] = pct_label
    
    def create_ml_learning_panel(self, parent):
        """Create ML pattern learning control panel"""
        panel, content = self.create_glass_panel(parent, "🧠 ML Pattern Learning")
        panel.pack(fill=tk.X, pady=(10, 0))
        
        # Status
        if not SKLEARN_AVAILABLE:
            tk.Label(content,
                    text="⚠️ scikit-learn not installed",
                    bg=self.COLORS['bg_panel'],
                    fg=self.COLORS['warning'],
                    font=('Segoe UI', 8)).pack(pady=5)
            tk.Label(content,
                    text="Install: pip install scikit-learn",
                    bg=self.COLORS['bg_panel'],
                    fg=self.COLORS['text_secondary'],
                    font=('Segoe UI', 7),
                    wraplength=160).pack(pady=(0, 5))
            return
        
        # ML Status indicators
        status_frame = tk.Frame(content, bg=self.COLORS['bg_panel'])
        status_frame.pack(fill=tk.X, pady=5)
        
        tk.Label(status_frame, text="Status:",
                bg=self.COLORS['bg_panel'],
                fg=self.COLORS['text_primary'],
                font=('Segoe UI', 8, 'bold')).pack(anchor='w')
        
        self.ml_status_label = tk.Label(status_frame,
                                        text="Not Trained",
                                        bg=self.COLORS['bg_panel'],
                                        fg=self.COLORS['text_secondary'],
                                        font=('Segoe UI', 8))
        self.ml_status_label.pack(anchor='w', pady=2)
        
        # Training samples count
        self.ml_samples_label = tk.Label(status_frame,
                                         text="Samples: 0",
                                         bg=self.COLORS['bg_panel'],
                                         fg=self.COLORS['text_secondary'],
                                         font=('Segoe UI', 7))
        self.ml_samples_label.pack(anchor='w')
        
        # Train button
        train_btn = tk.Button(content,
                             text="🎓 Train Model",
                             command=self.train_ml_model,
                             bg=self.COLORS['accent_blue'],
                             fg='white',
                             font=('Segoe UI', 8, 'bold'),
                             relief=tk.FLAT,
                             cursor='hand2',
                             padx=10,
                             pady=5)
        train_btn.pack(fill=tk.X, pady=(5, 3))
        self.add_button_hover_effect(train_btn, self.COLORS['accent_blue'], self.COLORS['accent_glow'])
        
        # Enable/Disable optimization
        self.ml_enabled_var = tk.BooleanVar(value=False)
        ml_check = tk.Checkbutton(content,
                                 text="Use ML Optimization",
                                 variable=self.ml_enabled_var,
                                 command=self.toggle_ml_optimization,
                                 bg=self.COLORS['bg_panel'],
                                 fg=self.COLORS['text_primary'],
                                 font=('Segoe UI', 8),
                                 selectcolor=self.COLORS['bg_secondary'],
                                 activebackground=self.COLORS['bg_panel'],
                                 activeforeground=self.COLORS['accent_blue'])
        ml_check.pack(anchor='w', pady=3)
        
        # Info
        info_label = tk.Label(content,
                             text="Learns from discoveries to optimize pattern selection",
                             bg=self.COLORS['bg_panel'],
                             fg=self.COLORS['text_secondary'],
                             font=('Segoe UI', 7),
                             wraplength=160)
        info_label.pack(anchor='w', pady=(5, 0))
    
    def create_filter_panel(self, parent):
        """Create advanced filter rules panel with TLD and keyword filtering"""
        panel, content = self.create_glass_panel(parent, "🔧 Filters")
        # Set fixed width for filter panel
        panel.config(width=170)
        panel.pack(side=tk.LEFT, fill=tk.Y, expand=False, padx=(5, 0))
        panel.pack_propagate(False)  # Prevent panel from expanding
        
        # Enable/Disable filters
        filter_toggle_frame = tk.Frame(content, bg=self.COLORS['bg_panel'])
        filter_toggle_frame.pack(fill=tk.X, pady=(0, 8))
        
        self.filter_enabled_var = tk.BooleanVar(value=False)
        filter_check = tk.Checkbutton(filter_toggle_frame,
                                      text="🔒 Enable Filters",
                                      variable=self.filter_enabled_var,
                                      command=self.toggle_filters,
                                      bg=self.COLORS['bg_panel'],
                                      fg=self.COLORS['text_primary'],
                                      font=('Segoe UI', 7, 'bold'),
                                      selectcolor=self.COLORS['bg_secondary'])
        filter_check.pack(anchor='w')
        
        # TLD Filtering Section
        tk.Frame(content, bg=self.COLORS['border_light'], height=1).pack(fill=tk.X, pady=(5, 5))
        
        tld_header = tk.Label(content, text="🌐 TLDs",
                             bg=self.COLORS['bg_panel'],
                             fg=self.COLORS['text_primary'],
                             font=('Segoe UI', 7, 'bold'))
        tld_header.pack(anchor='w', pady=(0, 3))
        
        tld_frame = tk.Frame(content, bg=self.COLORS['bg_panel'])
        tld_frame.pack(fill=tk.X, pady=(0, 5))
        
        common_tlds = ['.com', '.net', '.org', '.io', '.co', '.xyz']
        
        for i, tld in enumerate(common_tlds):
            var = tk.BooleanVar(value=True)
            cb = tk.Checkbutton(tld_frame, text=tld, variable=var,
                               bg=self.COLORS['bg_panel'],
                               fg=self.COLORS['text_primary'],
                               font=('Segoe UI', 7),
                               selectcolor=self.COLORS['bg_secondary'],
                               command=self.update_tld_filters)
            cb.grid(row=i//2, column=i%2, sticky='w', padx=2, pady=1)
            self.tld_vars[tld] = var
        
        # Keyword Blocking Section
        tk.Frame(content, bg=self.COLORS['border_light'], height=1).pack(fill=tk.X, pady=(5, 5))
        
        keyword_header = tk.Label(content, text="🚫 Keywords",
                                 bg=self.COLORS['bg_panel'],
                                 fg=self.COLORS['text_primary'],
                                 font=('Segoe UI', 7, 'bold'))
        keyword_header.pack(anchor='w', pady=(0, 2))
        
        keyword_desc = tk.Label(content, text="One per line:",
                               bg=self.COLORS['bg_panel'],
                               fg=self.COLORS['text_secondary'],
                               font=('Segoe UI', 6))
        keyword_desc.pack(anchor='w', pady=(0, 1))
        
        self.blocked_keywords_text = tk.Text(content, height=2,
                                            bg=self.COLORS['bg_secondary'],
                                            fg=self.COLORS['text_primary'],
                                            font=('Segoe UI', 7),
                                            relief=tk.FLAT,
                                            wrap=tk.WORD)
        self.blocked_keywords_text.pack(fill=tk.X, pady=(0, 3))
        self.blocked_keywords_text.insert('1.0', 'adult\ncasino\ngambling')
        
        # Apply keywords button
        apply_btn = tk.Button(content, text="✓ Apply",
                             command=self.update_blocked_keywords,
                             bg=self.COLORS['accent_blue'],
                             fg='white',
                             font=('Segoe UI', 6, 'bold'),
                             relief=tk.FLAT,
                             cursor='hand2',
                             padx=6,
                             pady=2)
        apply_btn.pack(anchor='w', pady=(0, 5))
        
        # Length Filters
        tk.Frame(content, bg=self.COLORS['border_light'], height=1).pack(fill=tk.X, pady=(5, 5))
        
        length_header = tk.Label(content, text="📏 Length",
                                bg=self.COLORS['bg_panel'],
                                fg=self.COLORS['text_primary'],
                                font=('Segoe UI', 7, 'bold'))
        length_header.pack(anchor='w', pady=(0, 3))
        
        # Min length row
        min_row = tk.Frame(content, bg=self.COLORS['bg_panel'])
        min_row.pack(fill=tk.X, pady=1)
        
        tk.Label(min_row, text="Min:",
                bg=self.COLORS['bg_panel'],
                fg=self.COLORS['text_primary'],
                font=('Segoe UI', 7),
                width=4,
                anchor='w').pack(side=tk.LEFT)
        
        self.min_length_var = tk.IntVar(value=3)
        min_spin = tk.Spinbox(min_row, from_=1, to=15,
                  textvariable=self.min_length_var,
                  width=4, font=('Segoe UI', 8),
                  command=self.update_filter_rules)
        min_spin.pack(side=tk.LEFT, padx=3)
        
        tk.Label(min_row, text="ch",
                bg=self.COLORS['bg_panel'],
                fg=self.COLORS['text_secondary'],
                font=('Segoe UI', 6)).pack(side=tk.LEFT)
        
        # Max length row
        max_row = tk.Frame(content, bg=self.COLORS['bg_panel'])
        max_row.pack(fill=tk.X, pady=1)
        
        tk.Label(max_row, text="Max:",
                bg=self.COLORS['bg_panel'],
                fg=self.COLORS['text_primary'],
                font=('Segoe UI', 7),
                width=4,
                anchor='w').pack(side=tk.LEFT)
        
        self.max_length_var = tk.IntVar(value=20)
        max_spin = tk.Spinbox(max_row, from_=5, to=30,
                  textvariable=self.max_length_var,
                  width=4, font=('Segoe UI', 8),
                  command=self.update_filter_rules)
        max_spin.pack(side=tk.LEFT, padx=3)
        
        tk.Label(max_row, text="ch",
                bg=self.COLORS['bg_panel'],
                fg=self.COLORS['text_secondary'],
                font=('Segoe UI', 6)).pack(side=tk.LEFT)
        
        # Performance Stats
        tk.Frame(content, bg=self.COLORS['border_light'], height=1).pack(fill=tk.X, pady=(5, 5))
        
        cache_header = tk.Label(content, text="📊 Stats",
                               bg=self.COLORS['bg_panel'],
                               fg=self.COLORS['text_primary'],
                               font=('Segoe UI', 7, 'bold'))
        cache_header.pack(anchor='w', pady=(0, 3))
        
        # Cache hits
        hits_frame = tk.Frame(content, bg=self.COLORS['bg_panel'])
        hits_frame.pack(fill=tk.X, pady=1)
        
        tk.Label(hits_frame, text="Cache:",
                bg=self.COLORS['bg_panel'],
                fg=self.COLORS['text_secondary'],
                font=('Segoe UI', 7),
                width=6,
                anchor='w').pack(side=tk.LEFT)
        
        self.cache_hits_label = tk.Label(hits_frame, text="0",
                                         bg=self.COLORS['bg_panel'],
                                         fg=self.COLORS['accent_green'],
                                         font=('Segoe UI', 8, 'bold'))
        self.cache_hits_label.pack(side=tk.LEFT, padx=3)
        
        # Cache size
        size_frame = tk.Frame(content, bg=self.COLORS['bg_panel'])
        size_frame.pack(fill=tk.X, pady=1)
        
        tk.Label(size_frame, text="DNS:",
                bg=self.COLORS['bg_panel'],
                fg=self.COLORS['text_secondary'],
                font=('Segoe UI', 7),
                width=6,
                anchor='w').pack(side=tk.LEFT)
        
        self.cache_size_label = tk.Label(size_frame, text="0",
                                         bg=self.COLORS['bg_panel'],
                                         fg=self.COLORS['accent_blue'],
                                         font=('Segoe UI', 8, 'bold'))
        self.cache_size_label.pack(side=tk.LEFT, padx=3)
        
        # Cache explanation
        cache_desc = tk.Label(content,
                             text="DNS cache speeds up repeat domain checks",
                             bg=self.COLORS['bg_panel'],
                             fg=self.COLORS['text_secondary'],
                             font=('Segoe UI', 7),
                             wraplength=160)
        cache_desc.pack(anchor='w', pady=(5, 0))
    
    def toggle_filters(self):
        """Toggle custom filters on/off"""
        self.explorer.filter_rules.use_custom_rules = self.filter_enabled_var.get()
        self.update_filter_rules()
    
    def update_filter_rules(self):
        """Update filter rules from GUI"""
        self.explorer.filter_rules.min_length = self.min_length_var.get()
        self.explorer.filter_rules.max_length = self.max_length_var.get()
    
    def update_tld_filters(self):
        """Update allowed TLDs based on checkboxes"""
        allowed_tlds = [tld for tld, var in self.tld_vars.items() if var.get()]
        self.explorer.filter_rules.allowed_tlds = allowed_tlds
        self.update_filter_rules()
    
    def update_blocked_keywords(self):
        """Update blocked keywords from text widget"""
        if self.blocked_keywords_text:
            keywords_text = self.blocked_keywords_text.get('1.0', tk.END)
            keywords = [k.strip().lower() for k in keywords_text.split('\n') if k.strip()]
            self.explorer.filter_rules.blocked_words = set(keywords)
            self.update_filter_rules()
            messagebox.showinfo("Keywords Updated", f"Blocked {len(keywords)} keywords")
    
    def create_activity_log(self, parent):
        """Create live activity log showing attempts"""
        panel, content = self.create_glass_panel(parent, "📡 Live Activity")
        panel.pack(fill=tk.BOTH, expand=True)
        
        text_frame = tk.Frame(content, bg=self.COLORS['bg_secondary'])
        text_frame.pack(fill=tk.BOTH, expand=True)
        
        self.activity_text = tk.Text(text_frame, 
                                     bg=self.COLORS['bg_secondary'],
                                     fg=self.COLORS['text_secondary'],
                                     font=('Consolas', 7),
                                     relief=tk.FLAT,
                                     wrap=tk.NONE)
        
        scrollbar = tk.Scrollbar(text_frame, command=self.activity_text.yview)
        self.activity_text.config(yscrollcommand=scrollbar.set)
        
        self.activity_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Enable mouse wheel scrolling only when hovering
        def _on_mousewheel(event):
            self.activity_text.yview_scroll(int(-1*(event.delta/120)), 'units')
        
        def _bind_mousewheel(event):
            self.activity_text.bind_all('<MouseWheel>', _on_mousewheel)
        
        def _unbind_mousewheel(event):
            self.activity_text.unbind_all('<MouseWheel>')
        
        self.activity_text.bind('<Enter>', _bind_mousewheel)
        self.activity_text.bind('<Leave>', _unbind_mousewheel)
        
        # Configure tags with brighter colors
        self.activity_text.tag_config('fail', foreground='#FF4444')  # Bright red
        self.activity_text.tag_config('success', foreground='#00FF00')  # Bright green
        self.activity_text.tag_config('dns', foreground=self.COLORS['warning'])
        
        self.activity_text.config(state=tk.DISABLED)
    
    def create_current_search_panel(self, parent):
        """Create compact current search display"""
        panel, content = self.create_glass_panel(parent, "🔍 Current Search")
        panel.pack(fill=tk.X, pady=(0, 5))
        
        # Compact inline display
        search_frame = tk.Frame(content, bg=self.COLORS['bg_panel'])
        search_frame.pack(fill=tk.X)
        
        self.current_domain_label = tk.Label(search_frame, 
                                             text="Ready to start...",
                                             bg=self.COLORS['bg_panel'],
                                             fg=self.COLORS['accent_teal'],
                                             font=('Segoe UI', 11, 'bold'))
        self.current_domain_label.pack(side=tk.LEFT, padx=(0, 15))
        
        self.current_pattern_label = tk.Label(search_frame, text="",
                                             bg=self.COLORS['bg_panel'],
                                             fg=self.COLORS['text_secondary'],
                                             font=self.fonts['body'])
        self.current_pattern_label.pack(side=tk.LEFT)
    
    def create_discoveries_panel(self, parent):
        """Create discovered websites list with card-based layout"""
        panel, content = self.create_glass_panel(parent, "✨ Discoveries")
        panel.pack(fill=tk.BOTH, expand=True)
        
        # Create canvas for scrolling
        canvas = tk.Canvas(content, bg=self.COLORS['bg_secondary'], 
                          highlightthickness=0)
        scrollbar = tk.Scrollbar(content, orient='vertical', command=canvas.yview)
        
        # Scrollable frame inside canvas
        self.discoveries_frame = tk.Frame(canvas, bg=self.COLORS['bg_secondary'])
        
        self.discoveries_frame.bind(
            '<Configure>',
            lambda e: canvas.configure(scrollregion=canvas.bbox('all'))
        )
        
        canvas.create_window((0, 0), window=self.discoveries_frame, anchor='nw', width=canvas.winfo_width())
        canvas.configure(yscrollcommand=scrollbar.set)
        
        # Make canvas expand with window
        def on_canvas_configure(event):
            canvas.itemconfig(canvas.find_withtag('all')[0], width=event.width)
        canvas.bind('<Configure>', on_canvas_configure)
        
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Enable mouse wheel scrolling
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), 'units')
        
        def _bind_mousewheel(event):
            canvas.bind_all('<MouseWheel>', _on_mousewheel)
        
        def _unbind_mousewheel(event):
            canvas.unbind_all('<MouseWheel>')
        
        canvas.bind('<Enter>', _bind_mousewheel)
        canvas.bind('<Leave>', _unbind_mousewheel)
        
        # Store canvas for later use
        self.discoveries_canvas = canvas
        
        # Initial message
        welcome_label = tk.Label(self.discoveries_frame,
                                text="Waiting for discoveries...",
                                bg=self.COLORS['bg_secondary'],
                                fg=self.COLORS['text_secondary'],
                                font=('Segoe UI', 9))
        welcome_label.pack(pady=20)
        self.discoveries_welcome = welcome_label
    
    def create_favorites_panel(self, parent):
        """Create favorites panel for saved sites"""
        panel, content = self.create_glass_panel(parent, "⭐ Favorites")
        panel.pack(fill=tk.BOTH, expand=True)
        
        text_frame = tk.Frame(content, bg=self.COLORS['bg_secondary'])
        text_frame.pack(fill=tk.BOTH, expand=True)
        
        self.favorites_text = tk.Text(text_frame, 
                                     bg=self.COLORS['bg_secondary'],
                                     fg=self.COLORS['text_primary'],
                                     font=('Consolas', 8),
                                     relief=tk.FLAT,
                                     wrap=tk.WORD,
                                     cursor='hand2')
        
        scrollbar = tk.Scrollbar(text_frame, command=self.favorites_text.yview)
        self.favorites_text.config(yscrollcommand=scrollbar.set)
        
        self.favorites_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Enable mouse wheel scrolling only when hovering
        def _on_mousewheel(event):
            self.favorites_text.yview_scroll(int(-1*(event.delta/120)), 'units')
        
        def _bind_mousewheel(event):
            self.favorites_text.bind_all('<MouseWheel>', _on_mousewheel)
        
        def _unbind_mousewheel(event):
            self.favorites_text.unbind_all('<MouseWheel>')
        
        self.favorites_text.bind('<Enter>', _bind_mousewheel)
        self.favorites_text.bind('<Leave>', _unbind_mousewheel)
        
        # Tags
        self.favorites_text.tag_config('domain',
                                      font=('Consolas', 9, 'bold'),
                                      foreground=self.COLORS['accent_blue'])
        self.favorites_text.tag_config('clickable',
                                      foreground=self.COLORS['accent_teal'])
        
        self.favorites_text.insert('1.0', "No favorites yet...\n", 'domain')
        self.favorites_text.config(state=tk.DISABLED)
        
        # Click to open
        def open_favorite(event):
            try:
                index = self.favorites_text.index(tk.CURRENT)
                line_start = f"{index.split('.')[0]}.0"
                line_end = f"{index.split('.')[0]}.end"
                line_text = self.favorites_text.get(line_start, line_end).strip()
                
                # Extract domain from line (format: "domain")
                if line_text and not line_text.startswith("No favorites"):
                    domain = line_text.strip()
                    if domain:
                        # Remove https:// if present (for backward compatibility)
                        domain = domain.replace('https://', '').replace('http://', '')
                        webbrowser.open(f'https://{domain}')
            except:
                pass
        
        self.favorites_text.bind('<Button-1>', open_favorite)
    
    def add_favorite(self, domain):
        """Add a site to favorites"""
        if domain not in self.favorites:
            self.favorites.append(domain)
            self.update_favorites_display()
            self.update_saves_display()  # Update saves panel too
            messagebox.showinfo("Saved!", f"⭐ {domain} added to saves!")
    
    def update_favorites_display(self):
        """Update the favorites panel display"""
        self.favorites_text.config(state=tk.NORMAL)
        self.favorites_text.delete('1.0', tk.END)
        
        if not self.favorites:
            self.favorites_text.insert('1.0', "No favorites yet...\n", 'domain')
        else:
            for i, domain in enumerate(self.favorites, 1):
                self.favorites_text.insert(tk.END, f"{domain}\n", 'domain')
        
        self.favorites_text.config(state=tk.DISABLED)
    
    def update_saves_display(self):
        """Update the saves panel with sophisticated cards"""
        if hasattr(self, 'saves_frame'):
            # Clear existing cards
            for widget in self.saves_frame.winfo_children():
                widget.destroy()
            
            if not self.favorites:
                # Show empty message
                self.saves_empty_label = tk.Label(self.saves_frame,
                                                 text="No saves yet...\nClick ⭐ on discovered sites",
                                                 bg=self.COLORS['bg_secondary'],
                                                 fg=self.COLORS['text_secondary'],
                                                 font=('Segoe UI', 8),
                                                 justify='center')
                self.saves_empty_label.pack(pady=20)
            else:
                # Create card for each saved site
                for domain in self.favorites:
                    self.create_save_card(domain)
    
    def create_save_card(self, domain):
        """Create a sophisticated card for a saved site"""
        # Card container with shadow
        card_shadow = tk.Frame(self.saves_frame, bg=self.COLORS['shadow_soft'])
        card_shadow.pack(fill=tk.X, padx=5, pady=3)
        
        # Main card with glow
        card_glow = tk.Frame(card_shadow, bg=self.COLORS['border_glow'])
        card_glow.pack(padx=1, pady=1, fill=tk.X)
        
        card = tk.Frame(card_glow,
                       bg=self.COLORS['bg_panel'],
                       highlightbackground=self.COLORS['border_light'],
                       highlightthickness=1)
        card.pack(padx=1, pady=1, fill=tk.X)
        
        # Card content
        content = tk.Frame(card, bg=self.COLORS['bg_panel'])
        content.pack(fill=tk.X, padx=8, pady=6)
        
        # Domain name (clickable)
        domain_label = tk.Label(content,
                               text=domain,
                               bg=self.COLORS['bg_panel'],
                               fg=self.COLORS['accent_teal'],
                               font=('Segoe UI', 9, 'bold'),
                               cursor='hand2')
        domain_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        domain_label.bind('<Button-1>', lambda e: webbrowser.open(f'https://{domain}'))
        
        # Button container
        btn_frame = tk.Frame(content, bg=self.COLORS['bg_panel'])
        btn_frame.pack(side=tk.RIGHT)
        
        # Visit button
        visit_btn = tk.Button(btn_frame,
                             text="🌐",
                             command=lambda: webbrowser.open(f'https://{domain}'),
                             bg=self.COLORS['accent_blue'],
                             fg='white',
                             font=('Segoe UI', 8),
                             relief=tk.FLAT,
                             cursor='hand2',
                             width=2)
        visit_btn.pack(side=tk.LEFT, padx=1)
        self.add_button_hover_effect(visit_btn, self.COLORS['accent_blue'], self.COLORS['accent_glow'])
        
        # Copy button
        copy_btn = tk.Button(btn_frame,
                            text="📋",
                            command=lambda: self.copy_to_clipboard(f'https://{domain}'),
                            bg=self.COLORS['accent_teal'],
                            fg='white',
                            font=('Segoe UI', 8),
                            relief=tk.FLAT,
                            cursor='hand2',
                            width=2)
        copy_btn.pack(side=tk.LEFT, padx=1)
        self.add_button_hover_effect(copy_btn, self.COLORS['accent_teal'], '#5FD8F8')
        
        # Unfavorite button
        unfav_btn = tk.Button(btn_frame,
                             text="✖",
                             command=lambda: self.remove_favorite(domain),
                             bg=self.COLORS['fail'],
                             fg='white',
                             font=('Segoe UI', 8, 'bold'),
                             relief=tk.FLAT,
                             cursor='hand2',
                             width=2)
        unfav_btn.pack(side=tk.LEFT, padx=1)
        self.add_button_hover_effect(unfav_btn, self.COLORS['fail'], '#F87A95')
        
        # Hover effects
        def on_enter(e):
            card.config(bg=self.COLORS['glass_overlay'])
        
        def on_leave(e):
            card.config(bg=self.COLORS['bg_panel'])
        
        for widget in [card, content, domain_label]:
            widget.bind('<Enter>', on_enter)
            widget.bind('<Leave>', on_leave)
    
    def remove_favorite(self, domain):
        """Remove a site from favorites"""
        if domain in self.favorites:
            self.favorites.remove(domain)
            self.update_favorites_display()
            self.update_saves_display()
            self.save_session()  # Save to persist the change
    
    def save_session(self):
        """Save current state to file"""
        session_data = {
            'favorites': self.favorites,
            'target_sites': self.target_sites_var.get(),
            'speed': self.speed_var.get(),
            'discoveries': [s for s in self.explorer.success_history[-100:]]  # Last 100
        }
        
        try:
            with open('session.json', 'w') as f:
                json.dump(session_data, f, indent=2)
        except Exception as e:
            print(f"Error saving session: {e}")
    
    def load_session(self):
        """Load saved session"""
        try:
            with open('session.json', 'r') as f:
                session = json.load(f)
            
            self.favorites = session.get('favorites', [])
            # Don't update display yet - UI not created
            # self.update_favorites_display() will be called after UI creation
            
            self.target_sites_var.set(session.get('target_sites', 5))
            self.speed_var.set(session.get('speed', '0.1'))
            
            print("Session loaded successfully")
        except FileNotFoundError:
            print("No saved session found")
        except Exception as e:
            print(f"Error loading session: {e}")
    
    def setup_autosave(self):
        """Setup auto-save every 5 minutes"""
        def autosave():
            if self.explorer.running or len(self.favorites) > 0:
                self.save_session()
            
            # Schedule next save
            self.root.after(300000, autosave)  # 5 minutes
        
        autosave()
    
    def start_exploration(self):
        """Start the exploration in a separate thread"""
        # Update explorer target sites
        self.explorer.target_sites = self.target_sites_var.get()
        self.explorer.reset_collection()
        
        self.explorer.running = True
        self.explorer.paused = False
        self.start_time = time.time()
        
        # Clear discoveries panel
        for widget in self.discoveries_frame.winfo_children():
            widget.destroy()
        welcome_label = tk.Label(self.discoveries_frame,
                                text="Waiting for discoveries...",
                                bg=self.COLORS['bg_secondary'],
                                fg=self.COLORS['text_secondary'],
                                font=('Segoe UI', 9))
        welcome_label.pack(pady=20)
        self.discoveries_welcome = welcome_label
        
        # Update button states
        self.start_btn.config(state=tk.DISABLED)
        self.pause_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.NORMAL)
        self.target_spinner.config(state=tk.DISABLED)  # Disable during search
        
        # Start exploration thread
        self.explorer_thread = threading.Thread(target=self.run_exploration, daemon=True)
        self.explorer_thread.start()
    
    def pause_exploration(self):
        """Pause the exploration"""
        self.explorer.pause()
        self.pause_btn.config(state=tk.DISABLED)
        self.resume_btn.config(state=tk.NORMAL)
        # Keep target spinner disabled during pause
    
    def resume_exploration(self):
        """Resume the exploration"""
        self.explorer.resume()
        self.pause_btn.config(state=tk.NORMAL)
        self.resume_btn.config(state=tk.DISABLED)
        # Keep target spinner disabled during active search
    
    def stop_exploration(self):
        """Stop the exploration with proper cleanup"""
        self.explorer.stop()
        
        # Wait for thread to finish (with timeout)
        if self.explorer_thread and self.explorer_thread.is_alive():
            self.explorer_thread.join(timeout=2.0)
        
        # Now update UI with proper synchronization
        self.target_spinner.config(state=tk.NORMAL)  # Re-enable after stop
        self.start_btn.config(state=tk.NORMAL)
        self.pause_btn.config(state=tk.DISABLED)
        self.resume_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.DISABLED)
    
    def train_ml_model(self):
        """Train the ML pattern learning model"""
        if not SKLEARN_AVAILABLE:
            messagebox.showerror("ML Not Available", 
                               "scikit-learn is not installed.\n\nInstall with: pip install scikit-learn")
            return
        
        # Disable button during training
        self.ml_status_label.config(text="Training...", fg=self.COLORS['warning'])
        self.root.update()
        
        def train_async():
            success = self.explorer.train_ml_model()
            
            def update_ui():
                if success:
                    ml_stats = self.explorer.get_ml_stats()
                    self.ml_status_label.config(text="✔ Trained", fg=self.COLORS['success'])
                    self.ml_samples_label.config(text=f"Samples: {ml_stats['training_samples']}")
                    messagebox.showinfo("ML Training Complete", 
                                       f"Model trained on {ml_stats['training_samples']} discoveries!\n\n"
                                       "Enable 'Use ML Optimization' to apply learned patterns.")
                else:
                    self.ml_status_label.config(text="⚠️ Training Failed", fg=self.COLORS['fail'])
                    messagebox.showwarning("Training Failed", 
                                          "Not enough data to train model.\n\n"
                                          "Collect at least 10 discoveries first.")
            
            self.root.after(0, update_ui)
        
        threading.Thread(target=train_async, daemon=True).start()
    
    def toggle_ml_optimization(self):
        """Toggle ML optimization on/off"""
        enabled = self.ml_enabled_var.get()
        
        if enabled:
            if not self.explorer.ml_trained:
                messagebox.showwarning("Model Not Trained", 
                                      "Train the ML model first before enabling optimization.")
                self.ml_enabled_var.set(False)
                return
            
            success = self.explorer.toggle_ml_optimization(True)
            if success:
                self.ml_status_label.config(text="✅ Active", fg=self.COLORS['accent_green'])
            else:
                messagebox.showerror("Optimization Failed", "Could not enable ML optimization.")
                self.ml_enabled_var.set(False)
        else:
            self.explorer.toggle_ml_optimization(False)
            self.ml_status_label.config(text="✔ Trained (Inactive)", fg=self.COLORS['text_secondary'])
        
        # Update button states
        self.start_btn.config(state=tk.NORMAL)
        self.pause_btn.config(state=tk.DISABLED)
        self.resume_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.DISABLED)
        
        # Show final stats
        self.show_final_stats()
    
    def run_exploration(self):
        """Run exploration loop in thread with timeout protection"""
        while self.explorer.running:
            if not self.explorer.paused:
                try:
                    # Execute with timeout protection
                    step_thread = threading.Thread(target=self.safe_explore_step, daemon=True)
                    step_thread.start()
                    step_thread.join(timeout=10)  # 10 second timeout
                    
                    if step_thread.is_alive():
                        print("Warning: Explore step timed out")
                except Exception as e:
                    print(f"Exploration error: {e}")
                
                time.sleep(max(0.01, float(self.speed_var.get())))
    
    def safe_explore_step(self):
        """Thread-safe exploration step"""
        try:
            self.explorer.explore_step()
        except Exception as e:
            print(f"Error in explore_step: {e}")
    
    def on_explorer_event(self, event_type, data):
        """Handle events from explorer"""
        if event_type == 'attempt':
            # Update current domain display
            self.root.after(0, lambda: self.update_current_search(data))
            # Update preview panel
            self.root.after(0, lambda: self.update_preview(data))
        
        elif event_type == 'success':
            # Add to discoveries list
            self.root.after(0, lambda: self.add_discovery(data))
        
        elif event_type == 'target_reached':
            # Show results window when target reached
            self.root.after(0, lambda: self.show_results_window(data))
        
        elif event_type == 'stats':
            # Update statistics display
            self.root.after(0, lambda: self.update_stats(data))
    
    def update_preview(self, data):
        """Update the preview panel with live generation details"""
        domain = data['domain']
        pattern_name = data['pattern'].replace('_', ' ').title()
        
        try:
            # Update pattern being used
            self.preview_pattern_label.config(text=f"⚙️ Pattern: {pattern_name}")
            
            # Update domain with animation effect (color changes)
            colors = ['#6BB6FF', '#3FB8E8', '#6FCF97', '#F5A524']
            color = colors[data['attempts'] % len(colors)]
            self.preview_domain_label.config(text=domain, fg=color)
            
            # Create breakdown of domain construction
            breakdown_text = self._generate_breakdown(domain, data['pattern'])
            self.preview_breakdown_label.config(text=breakdown_text)
            
        except Exception as e:
            print(f"Error updating preview: {e}")
    
    def _generate_breakdown(self, domain, pattern):
        """Generate a visual breakdown of how the domain was constructed"""
        # Split domain into base and TLD
        if '.' in domain:
            base, tld = domain.rsplit('.', 1)
            tld = '.' + tld
        else:
            base, tld = domain, ''
        
        # Analyze the base structure
        breakdown = []
        
        # Check for numbers
        import re
        numbers = re.findall(r'\d+', base)
        if numbers:
            breakdown.append(f"📊 Numbers: {', '.join(numbers)}")
        
        # Check for word patterns
        if pattern in ['word_number', 'word_mashup', 'two_words']:
            breakdown.append(f"📝 Word-based pattern")
        elif pattern in ['syllable_pattern', 'vowel_pattern']:
            breakdown.append(f"🔤 Phonetic pattern")
        elif pattern in ['brand_style', 'tech_term']:
            breakdown.append(f"🏢 Brand-style generation")
        
        # Show length
        breakdown.append(f"📏 Length: {len(base)} chars")
        
        # Show TLD
        if tld:
            breakdown.append(f"🌐 TLD: {tld}")
        
        return " • ".join(breakdown) if breakdown else "Analyzing..."
    
    def update_current_search(self, data):
        """Update activity log with ALL attempts"""
        domain = data['domain']
        pattern_name = data['pattern'].replace('_', ' ').title()
        
        # Log all attempts to activity log
        try:
            self.activity_text.config(state=tk.NORMAL)
            
            # Store the line position for this domain attempt
            # So we can remove it later if it's successful
            line_start = self.activity_text.index('end-1c linestart')
            
            # Show with red X for attempts
            msg = f"✗ {domain}\n"
            self.activity_text.insert(tk.END, msg, 'fail')
            self.activity_text.see(tk.END)
            
            # Store the line position indexed by domain for potential removal
            if not hasattr(self, 'attempt_lines'):
                self.attempt_lines = {}
            self.attempt_lines[domain] = line_start
            
            # Keep only last 300 lines for better visibility
            lines = int(self.activity_text.index('end-1c').split('.')[0])
            if lines > 300:
                self.activity_text.delete('1.0', f'{lines-300}.0')
            
            self.activity_text.config(state=tk.DISABLED)
        except Exception as e:
            print(f"Error updating activity log: {e}")
    
    def add_discovery(self, data):
        """Add a discovered website to the list with card and buttons"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        # Remove welcome message on first discovery
        if self.explorer.http_successes == 1:
            if hasattr(self, 'discoveries_welcome'):
                self.discoveries_welcome.destroy()
        
        # Create card frame
        card = tk.Frame(self.discoveries_frame,
                       bg=self.COLORS['bg_panel'],
                       highlightbackground=self.COLORS['border_light'],
                       highlightthickness=1)
        card.pack(fill=tk.X, padx=5, pady=3)
        
        # Card content
        card_content = tk.Frame(card, bg=self.COLORS['bg_panel'])
        card_content.pack(fill=tk.X, padx=8, pady=8)
        
        # Header row with number and timestamp
        header_row = tk.Frame(card_content, bg=self.COLORS['bg_panel'])
        header_row.pack(fill=tk.X)
        
        tk.Label(header_row,
                text=f"✨ #{self.explorer.http_successes} • {timestamp}",
                bg=self.COLORS['bg_panel'],
                fg=self.COLORS['success'],
                font=('Segoe UI', 8, 'bold')).pack(side=tk.LEFT)
        
        # Domain name with full URL format
        display_domain = f"https://{data['domain']}"
        domain_label = tk.Label(card_content,
                               text=display_domain,
                               bg=self.COLORS['bg_panel'],
                               fg=self.COLORS['accent_teal'],
                               font=('Consolas', 10, 'bold'))
        domain_label.pack(anchor='w', pady=(5, 2))
        
        # Info row
        info_text = f"{data['type']} | {data['pattern']}"
        
        info_label = tk.Label(card_content,
                             text=info_text,
                             bg=self.COLORS['bg_panel'],
                             fg=self.COLORS['text_secondary'],
                             font=('Segoe UI', 7))
        info_label.pack(anchor='w', pady=(0, 5))
        
        # Scroll to bottom to show new card
        self.discoveries_canvas.update_idletasks()
        self.discoveries_canvas.yview_moveto(1.0)
        
        # Update activity log with success
        self.activity_text.config(state=tk.NORMAL)
        
        # Remove the ✗ entry for this domain if it exists
        domain = data['domain']
        if hasattr(self, 'attempt_lines') and domain in self.attempt_lines:
            try:
                line_start = self.attempt_lines[domain]
                line_end = f"{line_start} lineend + 1c"
                self.activity_text.delete(line_start, line_end)
                del self.attempt_lines[domain]
            except:
                pass  # Line might have been auto-deleted if over 300 lines
        
        # Add success message
        self.activity_text.insert(tk.END, f"✓ {domain} FOUND!\n", 'success')
        self.activity_text.see(tk.END)
        self.activity_text.config(state=tk.DISABLED)
    
    def add_button_hover_effect(self, button, normal_color, hover_color):
        """Add hover effect to a button"""
        def on_enter(e):
            button['background'] = hover_color
        
        def on_leave(e):
            button['background'] = normal_color
        
        button.bind('<Enter>', on_enter)
        button.bind('<Leave>', on_leave)
    
    def copy_to_clipboard(self, text):
        """Copy text to clipboard"""
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()
        # Could add a brief visual feedback here
    
    def show_help_dialog(self):
        """Show help dialog with hotkeys and functions"""
        help_window = tk.Toplevel(self.root)
        help_window.title("❓ Help - Hotkeys & Functions")
        help_window.geometry("500x600")
        help_window.configure(bg=self.COLORS['bg_primary'])
        help_window.transient(self.root)
        help_window.resizable(False, False)
        
        # Header
        header = tk.Frame(help_window, bg=self.COLORS['accent_blue'], height=60)
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        
        tk.Label(header,
                text="⌨️ Keyboard Shortcuts & Features",
                bg=self.COLORS['accent_blue'],
                fg='white',
                font=('Segoe UI', 16, 'bold')).pack(pady=15)
        
        # Content area
        content = tk.Frame(help_window, bg=self.COLORS['bg_panel'])
        content.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Hotkeys list
        hotkeys = [
            ("🚀 F5", "Start exploration"),
            ("⏸️ Space", "Pause/Resume exploration"),
            ("⏹️ Esc", "Exit fullscreen mode"),
            ("💻 F11", "Toggle fullscreen"),
            ("🚪 Ctrl+Q", "Quit application"),
        ]
        
        tk.Label(content,
                text="Keyboard Shortcuts:",
                bg=self.COLORS['bg_panel'],
                fg=self.COLORS['text_primary'],
                font=('Segoe UI', 12, 'bold')).pack(anchor='w', pady=(0, 10))
        
        for key, description in hotkeys:
            row = tk.Frame(content, bg=self.COLORS['bg_panel'])
            row.pack(fill=tk.X, pady=3)
            
            tk.Label(row,
                    text=key,
                    bg=self.COLORS['bg_secondary'],
                    fg=self.COLORS['accent_blue'],
                    font=('Segoe UI', 10, 'bold'),
                    width=15,
                    anchor='w',
                    relief=tk.FLAT,
                    padx=8,
                    pady=4).pack(side=tk.LEFT, padx=(0, 10))
            
            tk.Label(row,
                    text=description,
                    bg=self.COLORS['bg_panel'],
                    fg=self.COLORS['text_secondary'],
                    font=('Segoe UI', 9),
                    anchor='w').pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        # Features section
        tk.Frame(content, bg=self.COLORS['border_light'], height=1).pack(fill=tk.X, pady=(15, 10))
        
        tk.Label(content,
                text="Features:",
                bg=self.COLORS['bg_panel'],
                fg=self.COLORS['text_primary'],
                font=('Segoe UI', 12, 'bold')).pack(anchor='w', pady=(0, 10))
        
        features = [
            "⭐ Save favorite sites by clicking the star button",
            "📸 Scan discovered sites to capture screenshots",
            "🤖 Train ML model to optimize pattern selection",
            "🔧 Enable custom filters for TLDs and keywords",
            "📊 Real-time statistics and pattern analysis",
            "📦 Export discoveries to HTML format",
        ]
        
        for feature in features:
            tk.Label(content,
                    text=f"  • {feature}",
                    bg=self.COLORS['bg_panel'],
                    fg=self.COLORS['text_secondary'],
                    font=('Segoe UI', 9),
                    anchor='w',
                    wraplength=440,
                    justify='left').pack(anchor='w', pady=2, padx=(0, 0))
        
        # Close button
        close_btn = tk.Button(help_window,
                             text="✔ Got it!",
                             command=help_window.destroy,
                             bg=self.COLORS['accent_green'],
                             fg='white',
                             font=('Segoe UI', 10, 'bold'),
                             relief=tk.FLAT,
                             cursor='hand2',
                             padx=20,
                             pady=8)
        close_btn.pack(pady=(10, 20))
        self.add_button_hover_effect(close_btn, self.COLORS['accent_green'], '#8FEF97')
    
    def update_stats(self, stats):
        """Update statistics display"""
        self.attempts_label.config(text=f"{stats['attempts']:,}")
        self.dns_label.config(text=f"{stats['dns_successes']}")
        self.http_label.config(text=f"{stats['http_successes']}")
        self.streak_label.config(text=str(stats['failure_streak']))
        
        # Update cache stats
        if hasattr(self, 'cache_hits_label'):
            self.cache_hits_label.config(text=str(self.explorer.dns_cache_hits))
        if hasattr(self, 'cache_size_label'):
            self.cache_size_label.config(text=str(len(DNS_CACHE)))
        
        # Update quality stats periodically
        if hasattr(self, 'total_saved_label') and stats['attempts'] % 10 == 0:
            try:
                db_stats = self.explorer.database.get_statistics()
                if hasattr(self, 'avg_quality_label'):
                    self.avg_quality_label.config(text=str(db_stats['avg_quality']))
                if hasattr(self, 'total_saved_label'):
                    self.total_saved_label.config(text=str(db_stats['total_discoveries']))
            except:
                pass
        
        # Update pattern weights
        for pattern in stats['patterns']:
            name = pattern['name']
            if name in self.pattern_progress_frames:
                self.pattern_progress_frames[name].place_configure(relwidth=pattern['weight'])
                self.pattern_labels[name].config(text=f"{pattern['weight']*100:.0f}%")
    
    def export_discoveries(self, sites, format='json'):
        """Export discoveries in various formats"""
        try:
            if format == 'json':
                with open('discoveries_export.json', 'w') as f:
                    json.dump(sites, f, indent=2)
                messagebox.showinfo("Exported", "Saved to discoveries_export.json")
            
            elif format == 'html':
                html = '''<!DOCTYPE html>
                <html>
                <head>
                    <title>Discovered Websites</title>
                    <style>
                        body { font-family: 'Segoe UI', sans-serif; background: #E6EDF5; padding: 20px; }
                        h1 { color: #4A9EFF; }
                        a { color: #3FB8E8; text-decoration: none; }
                        a:hover { text-decoration: underline; }
                        li { padding: 5px; }
                    </style>
                </head>
                <body>
                <h1>✨ Discovered Websites</h1>
                <ul>
                '''
                
                for site in sites:
                    html += f'<li><a href="https://{site["domain"]}" target="_blank">https://{site["domain"]}</a> - {site.get("type", "unknown")}</li>\n'
                
                html += '</ul></body></html>'
                
                with open('discoveries_export.html', 'w') as f:
                    f.write(html)
                messagebox.showinfo("Exported", "Saved to discoveries_export.html")
            
            elif format == 'txt':
                with open('discoveries_export.txt', 'w') as f:
                    f.write('Discovered Websites\n')
                    f.write('==================\n\n')
                    for site in sites:
                        f.write(f"{site['domain']}\n")
                messagebox.showinfo("Exported", "Saved to discoveries_export.txt")
        
        except Exception as e:
            messagebox.showerror("Export Error", f"Failed to export: {e}")
    
    def batch_open_sites(self, sites):
        """Open multiple sites with delay"""
        def open_batch():
            for i, site in enumerate(sites):
                domain = site if isinstance(site, str) else site['domain']
                webbrowser.open(f'https://{domain}')
                time.sleep(1)  # 1 second between opens
                
                # Update status
                self.root.after(0, lambda idx=i+1, total=len(sites): 
                    print(f"Opened {idx}/{total}"))
        
        if len(sites) > 10:
            if not messagebox.askyesno("Batch Open", f"Open {len(sites)} sites in browser?\nThis may take a while."):
                return
        
        threading.Thread(target=open_batch, daemon=True).start()
        messagebox.showinfo("Opening", f"Opening {len(sites)} sites...")
    
    def animate_pulse(self):
        """Simple animation loop"""
        self.pulse_state = (self.pulse_state + 1) % 60
        self.root.after(50, self.animate_pulse)
    
    def update_display(self):
        """Periodic display update"""
        if self.explorer.running and self.start_time:
            runtime = int(time.time() - self.start_time)
            mins, secs = divmod(runtime, 60)
            
            if mins > 0:
                time_str = f"{mins}m{secs}s"
            else:
                time_str = f"{secs}s"
            
            self.runtime_label.config(text=time_str)
        
        self.root.after(1000, self.update_display)
    
    def show_final_stats(self):
        """Show final statistics dialog"""
        stats = self.explorer.get_stats()
        
        msg = f"Total Attempts: {stats['attempts']}\n"
        msg += f"DNS Hits: {stats['dns_successes']}\n"
        msg += f"Websites Found: {stats['http_successes']}\n"
        
        if self.start_time:
            runtime = time.time() - self.start_time
            msg += f"\nRuntime: {runtime:.1f}s\n"
        
        messagebox.showinfo("Complete", msg)
    
    def show_results_window(self, sites):
        """Show sophisticated results window with card-based layout"""
        # Stop exploration and reset buttons
        self.explorer.stop()
        self.explorer_thread = None  # Clear thread reference
        
        # Small delay to ensure thread stops
        time.sleep(0.1)
        
        self.start_btn.config(state=tk.NORMAL)
        self.pause_btn.config(state=tk.DISABLED)
        self.resume_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.DISABLED)
        self.target_spinner.config(state=tk.NORMAL)  # Re-enable after completion
        
        # Create results window
        if self.results_window:
            try:
                self.results_window.destroy()
            except:
                pass
        
        self.results_window = tk.Toplevel(self.root)
        self.results_window.title("🎯 Discovered Websites")
        self.results_window.geometry("750x600")
        self.results_window.configure(bg=self.COLORS['bg_primary'])
        self.results_window.transient(self.root)
        self.results_window.resizable(True, True)
        
        # Main container with gradient background
        container = tk.Frame(self.results_window, bg=self.COLORS['bg_primary'])
        container.pack(fill=tk.BOTH, expand=True, padx=15, pady=15)
        
        # Header with glass effect
        header_glow = tk.Frame(container, bg=self.COLORS['border_glow'])
        header_glow.pack(fill=tk.X, pady=(0, 12))
        
        header = tk.Frame(header_glow, bg=self.COLORS['bg_panel'],
                         highlightbackground=self.COLORS['border_light'],
                         highlightthickness=1)
        header.pack(padx=2, pady=2, fill=tk.X)
        
        # Title with icon
        title_frame = tk.Frame(header, bg=self.COLORS['bg_panel'])
        title_frame.pack(fill=tk.X, padx=15, pady=10)
        
        tk.Label(title_frame,
                text=f"✨ Discovered {len(sites)} Websites",
                bg=self.COLORS['bg_panel'],
                fg=self.COLORS['accent_blue'],
                font=('Segoe UI', 16, 'bold')).pack(side=tk.LEFT)
        
        # Action buttons with rounded style (will configure commands after cards are created)
        btn_frame = tk.Frame(title_frame, bg=self.COLORS['bg_panel'])
        btn_frame.pack(side=tk.RIGHT)
        
        scan_btn = tk.Button(btn_frame,
                            text="🔍 Scan",
                            bg=self.COLORS['accent_blue'],
                            fg='white',
                            font=('Segoe UI', 9, 'bold'),
                            relief=tk.FLAT,
                            cursor='hand2',
                            padx=12,
                            pady=6)
        scan_btn.pack(side=tk.LEFT, padx=3)
        
        clear_btn = tk.Button(btn_frame,
                             text="🗑️ Clear",
                             command=lambda: self.clear_results(self.results_window),
                             bg=self.COLORS['fail'],
                             fg='white',
                             font=('Segoe UI', 9, 'bold'),
                             relief=tk.FLAT,
                             cursor='hand2',
                             padx=12,
                             pady=6)
        clear_btn.pack(side=tk.LEFT, padx=3)
        
        export_btn = tk.Button(btn_frame,
                              text="💾 Export",
                              command=lambda: self.export_discoveries(sites, 'html'),
                              bg=self.COLORS['accent_green'],
                              fg='white',
                              font=('Segoe UI', 9, 'bold'),
                              relief=tk.FLAT,
                              cursor='hand2',
                              padx=12,
                              pady=6)
        export_btn.pack(side=tk.LEFT, padx=3)
        
        # Info banner
        info_banner = tk.Frame(container, bg=self.COLORS['accent_teal'])
        info_banner.pack(fill=tk.X, pady=(0, 10))
        
        tk.Label(info_banner,
                text="💡 Use Visit/Copy buttons • Scan to detect parking sites",
                bg=self.COLORS['accent_teal'],
                fg='white',
                font=('Segoe UI', 8, 'bold')).pack(pady=5)
        
        # Scrollable cards container
        cards_frame = tk.Frame(container, bg=self.COLORS['bg_secondary'],
                              highlightbackground=self.COLORS['border_light'],
                              highlightthickness=1)
        cards_frame.pack(fill=tk.BOTH, expand=True)
        
        canvas = tk.Canvas(cards_frame, bg=self.COLORS['bg_secondary'],
                          highlightthickness=0)
        scrollbar = tk.Scrollbar(cards_frame, orient='vertical', command=canvas.yview)
        scrollable_cards = tk.Frame(canvas, bg=self.COLORS['bg_secondary'])
        
        scrollable_cards.bind(
            '<Configure>',
            lambda e: canvas.configure(scrollregion=canvas.bbox('all'))
        )
        
        canvas.create_window((0, 0), window=scrollable_cards, anchor='nw')
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Mouse wheel scrolling only in this section
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), 'units')
        
        def _bind_mousewheel(event):
            canvas.bind_all('<MouseWheel>', _on_mousewheel)
        
        def _unbind_mousewheel(event):
            canvas.unbind_all('<MouseWheel>')
        
        canvas.bind('<Enter>', _bind_mousewheel)
        canvas.bind('<Leave>', _unbind_mousewheel)
        
        # Create site cards
        sites_cards = []
        for i, site in enumerate(sites):
            card_data = self.create_site_card(scrollable_cards, site, i+1)
            sites_cards.append(card_data)
        
        # Configure scan button command now that cards are created
        scan_btn.config(command=lambda: self.scan_redirects_cards(sites_cards))
    
    def create_site_card(self, parent, site, index):
        """Create a sophisticated site card with screenshot"""
        domain = site['domain']
        pattern = site['pattern'].replace('_', ' ').title()
        site_type = site.get('type', 'unknown')
        
        # Card container with shadow
        card_shadow = tk.Frame(parent, bg=self.COLORS['shadow_soft'])
        card_shadow.pack(fill=tk.X, padx=10, pady=5)
        
        # Main card with glow
        card_glow = tk.Frame(card_shadow, bg=self.COLORS['border_glow'])
        card_glow.pack(padx=1, pady=1, fill=tk.X)
        
        card = tk.Frame(card_glow, bg=self.COLORS['bg_panel'],
                       highlightbackground=self.COLORS['border_light'],
                       highlightthickness=1,
                       cursor='hand2')
        card.pack(padx=1, pady=1, fill=tk.X)
        
        # Card content
        content = tk.Frame(card, bg=self.COLORS['bg_panel'])
        content.pack(fill=tk.X, padx=12, pady=10)
        
        # Left side - number badge
        left = tk.Frame(content, bg=self.COLORS['bg_panel'])
        left.pack(side=tk.LEFT, padx=(0, 10))
        
        badge = tk.Frame(left, bg=self.COLORS['accent_blue'], width=35, height=35)
        badge.pack_propagate(False)
        badge.pack()
        
        tk.Label(badge, text=str(index),
                bg=self.COLORS['accent_blue'],
                fg='white',
                font=('Segoe UI', 13, 'bold')).pack(expand=True)
        
        # Middle - domain info
        middle = tk.Frame(content, bg=self.COLORS['bg_panel'])
        middle.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Domain name (clickable) with full URL format
        display_domain = f"https://{domain}"
        domain_label = tk.Label(middle, text=display_domain,
                               bg=self.COLORS['bg_panel'],
                               fg=self.COLORS['accent_teal'],
                               font=('Segoe UI', 11, 'bold'),
                               cursor='hand2')
        domain_label.pack(anchor='w')
        
        # Pattern and type info
        info_text = f"Pattern: {pattern} • Type: {site_type}"
        
        tk.Label(middle, text=info_text,
                bg=self.COLORS['bg_panel'],
                fg=self.COLORS['text_secondary'],
                font=('Segoe UI', 8)).pack(anchor='w', pady=(2, 0))
        
        # Button row below info
        button_row = tk.Frame(middle, bg=self.COLORS['bg_panel'])
        button_row.pack(anchor='w', pady=(5, 0))
        
        # Visit button
        visit_btn = tk.Button(button_row,
                             text="🌐 Visit",
                             command=lambda d=domain: webbrowser.open(f'https://{d}'),
                             bg=self.COLORS['accent_blue'],
                             fg='white',
                             font=('Segoe UI', 7, 'bold'),
                             relief=tk.FLAT,
                             cursor='hand2',
                             padx=10,
                             pady=3)
        visit_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        # Copy button
        copy_btn = tk.Button(button_row,
                            text="📋 Copy",
                            command=lambda d=domain: self.copy_to_clipboard(f'https://{d}'),
                            bg=self.COLORS['accent_teal'],
                            fg='white',
                            font=('Segoe UI', 7, 'bold'),
                            relief=tk.FLAT,
                            cursor='hand2',
                            padx=10,
                            pady=3)
        copy_btn.pack(side=tk.LEFT)
        
        # Add hover effects to buttons
        self.add_button_hover_effect(visit_btn, self.COLORS['accent_blue'], self.COLORS['accent_glow'])
        self.add_button_hover_effect(copy_btn, self.COLORS['accent_teal'], '#5FD8F8')
        
        # Screenshot section (below domain info)
        screenshot_frame = tk.Frame(middle, bg=self.COLORS['bg_secondary'],
                                   highlightbackground=self.COLORS['border_light'],
                                   highlightthickness=1,
                                   height=150)
        screenshot_frame.pack(fill=tk.BOTH, expand=True, pady=(8, 0))
        screenshot_frame.pack_propagate(False)  # Prevent frame from shrinking
        
        # Placeholder for screenshot (will be loaded during scan)
        screenshot_label = tk.Label(screenshot_frame,
                                   text="📸 Click 'Scan' to capture screenshot",
                                   bg=self.COLORS['bg_secondary'],
                                   fg=self.COLORS['text_secondary'],
                                   font=('Segoe UI', 8))
        screenshot_label.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
        
        # Right side - save button and status indicator
        right = tk.Frame(content, bg=self.COLORS['bg_panel'])
        right.pack(side=tk.RIGHT, padx=(10, 0))
        
        # Save button
        save_btn = tk.Button(right, text="⭐",
                            bg=self.COLORS['warning'],
                            fg='white',
                            font=('Segoe UI', 11, 'bold'),
                            relief=tk.FLAT,
                            cursor='hand2',
                            width=2,
                            command=lambda d=domain: self.add_favorite(d))
        save_btn.pack(pady=(0, 3))
        
        status_label = tk.Label(right, text="⚪",
                               bg=self.COLORS['bg_panel'],
                               font=('Segoe UI', 16))
        status_label.pack()
        
        # Hover effects for card (no click to open)
        def on_enter(e):
            card.config(bg=self.COLORS['glass_overlay'])
        
        def on_leave(e):
            card.config(bg=self.COLORS['bg_panel'])
        
        # Bind hover events (removed click-to-open since we have buttons)
        for widget in [card, content, left, middle, domain_label, badge]:
            widget.bind('<Enter>', on_enter)
            widget.bind('<Leave>', on_leave)
        
        return {'card': card, 'status': status_label, 'domain': domain, 'screenshot_label': screenshot_label}
    
    def scan_redirects_cards(self, cards):
        """Scan sites for redirects to sale pages with card updates"""
        sale_keywords = [
            # GoDaddy variations and URLs
            'godaddy', 'go daddy', 'godaddy.com', 'secureserver.net',
            'forsale.godaddy.com', 'forsale.godaddy', 'gdauctionspremium',
            # Afternic
            'afternic.com', 'afternic', 'www.afternic.com',
            # HugeDomains
            'hugedomains.com', 'hugedomains', 'www.hugedomains.com',
            # Domain Web Center
            'domainwebcenter.com', 'domainwebcenter', 'domain web center',
            # Lander pages (common pattern)
            '/lander', 'example/lander', 'lander.php', 'lander.html',
            # Major domain marketplaces
            'sedo', 'dan.com', 'bodis', 'atom.com', 'atom',
            # Parking services
            'parkingcrew', 'sedoparking', 'domainparking', 'parked domain',
            'namejet', 'snapnames', 'dropcatch', 'dynadot',
            # Sale/Buy keywords
            'domain for sale', 'buy this domain', 'domain is for sale',
            'purchase this domain', 'buy now', 'make an offer',
            'this domain may be for sale', 'inquire about this domain',
            'premium domain', 'for sale by owner', 'domain name for sale',
            # Other services
            'undeveloped', 'domainmarket', 'epik.com', 'name.com parking',
            'parking page', 'domain parking', 'expired domain',
            'backorder', 'registry', 'registrar',
            # Content indicators
            'related links', 'sponsored listings', 'advertisements',
            'coming soon', 'under construction', 'this page is parked free'
        ]
        
        def scan_thread():
            import urllib.request
            import urllib.error
            
            for card_data in cards:
                domain = card_data['domain']
                status_label = card_data['status']
                screenshot_label = card_data.get('screenshot_label')
                
                # Show scanning indicator
                if screenshot_label:
                    self.root.after(0, lambda lbl=screenshot_label: lbl.config(
                        text="🔄 Scanning...",
                        fg=self.COLORS['accent_blue']) if lbl.winfo_exists() else None)
                
                try:
                    url = f'http://{domain}'
                    req = urllib.request.Request(url, headers={
                        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                    })
                    
                    with urllib.request.urlopen(req, timeout=8) as response:
                        # Check final URL after ALL redirects
                        final_url = response.geturl().lower()
                        
                        # Read more content for better detection
                        content = response.read(5000).decode('utf-8', errors='ignore').lower()
                        
                        # Capture screenshot during scan
                        if screenshot_label:
                            photo = self.screenshot_capture.capture_screenshot(domain, width=240, height=135)
                            if photo:
                                self.root.after(0, lambda lbl=screenshot_label, p=photo: (
                                    lbl.config(image=p, text=""),
                                    setattr(lbl, 'image', p)  # Keep reference
                                ) if lbl.winfo_exists() else None)
                            else:
                                self.root.after(0, lambda lbl=screenshot_label: lbl.config(
                                    text="⚠️ Screenshot failed",
                                    fg=self.COLORS['text_secondary']) if lbl.winfo_exists() else None)
                        
                        is_sale = False
                        
                        # Check if redirected to known sale sites
                        sale_domains = [
                            'afternic.com', 'forsale.godaddy.com', 'hugedomains.com',
                            'domainwebcenter.com', 'sedo.com', 'dan.com', 'bodis.com',
                            'undeveloped.com', 'parkingcrew.net', 'sedoparking.com'
                        ]
                        
                        for sale_domain in sale_domains:
                            if sale_domain in final_url:
                                is_sale = True
                                break
                        
                        # Check for /lander or other sale paths in URL
                        if '/lander' in final_url or 'lander.php' in final_url:
                            is_sale = True
                        
                        # If not found in URL, check content
                        if not is_sale:
                            for keyword in sale_keywords:
                                if keyword in final_url or keyword in content:
                                    is_sale = True
                                    break
                        
                        # Update card status in main thread
                        if is_sale:
                            self.root.after(0, lambda lbl=status_label: 
                                          lbl.config(text="⚠️", fg=self.COLORS['warning']) if lbl.winfo_exists() else None)
                        else:
                            self.root.after(0, lambda lbl=status_label: 
                                          lbl.config(text="✅", fg=self.COLORS['success']) if lbl.winfo_exists() else None)
                
                except urllib.error.HTTPError as e:
                    # Even HTTP errors might indicate a real site
                    if e.code in [403, 401]:  # Forbidden/Unauthorized = real site
                        self.root.after(0, lambda lbl=status_label: 
                                      lbl.config(text="✅", fg=self.COLORS['success']) if lbl.winfo_exists() else None)
                    else:
                        self.root.after(0, lambda lbl=status_label: 
                                      lbl.config(text="⚠️", fg=self.COLORS['warning']) if lbl.winfo_exists() else None)
                    
                    # Still try to capture screenshot on error
                    if screenshot_label:
                        self.root.after(0, lambda lbl=screenshot_label: lbl.config(
                            text="⚠️ Page error",
                            fg=self.COLORS['text_secondary']) if lbl.winfo_exists() else None)
                except:
                    # Mark as uncertain
                    self.root.after(0, lambda lbl=status_label: 
                                  lbl.config(text="⚠️", fg=self.COLORS['warning']) if lbl.winfo_exists() else None)
                    
                    # Screenshot failed
                    if screenshot_label:
                        self.root.after(0, lambda lbl=screenshot_label: lbl.config(
                            text="❌ Connection failed",
                            fg=self.COLORS['text_secondary']) if lbl.winfo_exists() else None)
                
                time.sleep(0.5)  # Delay between requests (increased for screenshots)
        
        # Run scan in background thread
        threading.Thread(target=scan_thread, daemon=True).start()
        messagebox.showinfo("Scanning", "Scanning sites for redirects...\nWatch the status indicators update!")
    
    def clear_results(self, window):
        """Clear results and close window"""
        window.destroy()
        self.results_window = None


def main():
    """Main entry point"""
    root = tk.Tk()
    app = ExplorerGUI(root)
    root.mainloop()


if __name__ == '__main__':
    main()
