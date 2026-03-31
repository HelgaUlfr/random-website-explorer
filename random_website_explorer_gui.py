#!/usr/bin/env python3
"""
Website Explorer Pro v2.0
Enhanced random website discovery with parallel scanning, WHOIS date detection,
Markov chain generation, 22 generation strategies, and a refined GUI.
"""

import random
import socket
import time
import json
import webbrowser
import threading
import re
import sqlite3
import os
import hashlib
from datetime import datetime, timedelta
from collections import defaultdict, deque
from typing import Dict, List, Optional, Tuple
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, font as tkfont, simpledialog
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
import urllib.request
import urllib.error
import urllib.parse

# ── Optional library checks ───────────────────────────────────────────────────
try:
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

try:
    import whois as python_whois
    WHOIS_AVAILABLE = True
except ImportError:
    WHOIS_AVAILABLE = False

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.ensemble import RandomForestClassifier
    import numpy as np
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False

try:
    from PIL import Image, ImageTk
    import io
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.common.exceptions import WebDriverException, TimeoutException
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False

# ── Vocabulary Lists ──────────────────────────────────────────────────────────
COMMON_WORDS = [
    # Tech
    'app', 'web', 'net', 'tech', 'digital', 'online', 'smart', 'quick', 'fast',
    'easy', 'simple', 'pro', 'hub', 'zone', 'world', 'global', 'code', 'dev',
    'data', 'cloud', 'server', 'host', 'byte', 'bit', 'node', 'api', 'bot',
    # Colors
    'blue', 'red', 'green', 'black', 'white', 'gold', 'silver', 'crimson',
    'azure', 'violet', 'amber', 'coral', 'teal', 'jade', 'ruby', 'indigo',
    # Animals
    'cat', 'dog', 'fox', 'bear', 'lion', 'tiger', 'eagle', 'wolf', 'bird',
    'fish', 'hawk', 'owl', 'panda', 'whale', 'dolphin', 'shark', 'raven',
    'falcon', 'lynx', 'cobra', 'gecko', 'viper', 'elk', 'deer', 'rhino',
    # Nature
    'fire', 'water', 'earth', 'wind', 'sky', 'sea', 'ocean', 'river', 'lake',
    'mountain', 'forest', 'storm', 'thunder', 'crystal', 'stone', 'iron',
    'steel', 'ember', 'frost', 'shadow', 'light', 'dawn', 'dusk', 'mist',
    # Business
    'shop', 'store', 'market', 'trade', 'deal', 'buy', 'sell', 'pay', 'fund',
    'bank', 'cash', 'coin', 'mint', 'vault', 'trust', 'prime', 'elite', 'corp',
    'group', 'team', 'club', 'guild', 'union', 'media', 'brand', 'press',
    # Concepts
    'home', 'life', 'love', 'hope', 'dream', 'vision', 'quest', 'epic',
    'legend', 'hero', 'brave', 'bold', 'swift', 'sharp', 'pure', 'zen',
    'nova', 'apex', 'peak', 'summit', 'zenith', 'orbit', 'forge', 'craft',
    # Actions
    'run', 'fly', 'build', 'make', 'find', 'seek', 'help', 'grow', 'rise',
    'leap', 'dash', 'zoom', 'ping', 'push', 'pull', 'sync', 'link', 'boost',
    # Modifiers
    'super', 'mega', 'ultra', 'hyper', 'turbo', 'nano', 'micro', 'macro',
    'next', 'neo', 'meta', 'core', 'alpha', 'beta', 'gamma', 'delta', 'omega',
    # Food/Lifestyle
    'coffee', 'food', 'pizza', 'burger', 'tea', 'juice', 'fresh', 'bloom',
    'sprout', 'leaf', 'vine', 'grove', 'garden', 'harvest', 'seed', 'glow',
    # General
    'time', 'day', 'night', 'now', 'space', 'place', 'point', 'track', 'path',
    'route', 'bridge', 'gate', 'key', 'power', 'wave', 'flow', 'grid', 'mesh',
    'flux', 'pulse', 'spark', 'beam', 'arc', 'edge', 'ridge', 'peak', 'bay',
    'cove', 'haven', 'atlas', 'axiom', 'cipher', 'vortex', 'nexus', 'prism',
    'zenith', 'pivot', 'vertex', 'vector', 'signal', 'anchor', 'beacon',
]

GEOGRAPHIC_WORDS = [
    # US Cities
    'austin', 'boston', 'denver', 'miami', 'phoenix', 'dallas', 'portland',
    'seattle', 'raleigh', 'tampa', 'vegas', 'brooklyn', 'harlem', 'nashville',
    'memphis', 'richmond', 'savannah', 'tucson', 'fresno', 'spokane', 'boise',
    # World Cities
    'london', 'paris', 'berlin', 'tokyo', 'sydney', 'dubai', 'cairo', 'oslo',
    'rome', 'venice', 'milan', 'vienna', 'prague', 'warsaw', 'kyoto', 'seoul',
    'lima', 'quito', 'bogota', 'nairobi', 'lagos', 'accra', 'tunis', 'rabat',
    # Geographic features
    'ridge', 'valley', 'canyon', 'delta', 'basin', 'cape', 'haven', 'harbor',
    'shore', 'coast', 'cliff', 'mesa', 'dune', 'tundra', 'lagoon', 'atoll',
]

FIRST_NAMES = [
    'alex', 'sam', 'ryan', 'mike', 'john', 'jake', 'luke', 'adam', 'mark',
    'kate', 'anna', 'emma', 'lisa', 'sara', 'amy', 'zoe', 'mae', 'evan',
    'max', 'ben', 'tom', 'dan', 'joe', 'rob', 'leo', 'eli', 'kai', 'jax',
    'ivy', 'ava', 'mia', 'nora', 'claire', 'grace', 'faith', 'hope', 'joy',
]

LAST_NAMES = [
    'smith', 'jones', 'brown', 'davis', 'miller', 'wilson', 'moore', 'taylor',
    'white', 'hall', 'lee', 'king', 'scott', 'green', 'young', 'hill', 'cook',
    'ward', 'fox', 'reed', 'west', 'carr', 'lane', 'bell', 'wade', 'gray',
    'stone', 'wood', 'ford', 'brooks', 'wells', 'cross', 'price', 'hunt',
]

INDUSTRY_TERMS = [
    # SaaS / Tech
    'devops', 'agile', 'saas', 'paas', 'docker', 'serverless', 'graphql',
    'microservice', 'blockchain', 'neural', 'vector', 'tensor', 'lambda',
    # Finance
    'fintech', 'payment', 'wallet', 'ledger', 'equity', 'capital', 'portfolio',
    'dividend', 'yield', 'forex', 'crypto', 'stock', 'venture', 'hedge',
    # Health
    'wellness', 'clinic', 'therapy', 'pharma', 'biotech', 'genomics', 'vital',
    'telemed', 'nutrition', 'fitness', 'mindful', 'holistic', 'remedy', 'pulse',
    # Creative
    'studio', 'pixel', 'canvas', 'palette', 'render', 'motion', 'shutter',
    'creative', 'visual', 'brand', 'artisan', 'craft', 'sketch', 'inkwork',
    # Education
    'learn', 'study', 'teach', 'tutor', 'academy', 'scholar', 'mentor', 'skill',
]

POP_CULTURE = [
    'retro', 'arcade', 'pixel', 'voxel', 'neon', 'synth', 'cyber', 'punk',
    'steam', 'diesel', 'atom', 'solar', 'lunar', 'astro', 'cosmo', 'galactic',
    'myth', 'lore', 'saga', 'rune', 'tome', 'glyph', 'totem', 'relic', 'realm',
    'quest', 'dungeon', 'castle', 'knight', 'paladin', 'druid', 'bard', 'mage',
    'starship', 'nebula', 'quasar', 'pulsar', 'warp', 'hyperspace', 'photon',
]

STARTUP_PREFIXES = [
    'my', 'get', 'go', 'we', 'the', 'pro', 'ultra', 'mega', 'super', 'neo',
    'meta', 'next', 'true', 'real', 'open', 'smart', 'fast', 'easy', 'just',
    'one', 'any', 'now', 'new', 'top', 'hot', 'use', 'try', 'run', 'fly',
]

STARTUP_SUFFIXES = [
    'ly', 'fy', 'io', 'sy', 'ify', 'hub', 'lab', 'box', 'hq', 'base', 'zone',
    'spot', 'ai', 'app', 'co', 'pro', 'plus', 'go', 'up', 'on', 'er', 'ment',
    'ness', 'tion', 'ful', 'able', 'ive', 'ous', 'ward', 'wise', 'craft',
]

TLD_LIST    = ['.com', '.net', '.org', '.io', '.co', '.app', '.xyz', '.online',
               '.dev', '.ai', '.tech', '.me', '.info', '.site', '.web']
TLD_WEIGHTS = [0.45,  0.12,  0.08,  0.08,  0.05,  0.04,  0.03,  0.03,
               0.03,  0.02,  0.02,  0.01,  0.01,  0.01,  0.01]

PARKING_DOMAINS = [
    'godaddy.com', 'sedo.com', 'afternic.com', 'dan.com', 'parkingcrew.com',
    'bodis.com', 'sedoparking.com', 'hugedomains.com', 'domainwebcenter.com',
    'above.com', 'undeveloped.com', 'epik.com', 'namejet.com', 'snapnames.com',
    'parkweb.com', 'domainactive.com',
]

SALE_KEYWORDS = [
    'domain for sale', 'buy this domain', 'domain is for sale', 'purchase this domain',
    'domain may be for sale', 'domain name for sale', 'make an offer', 'buy now',
    'domain parking', 'parked domain', 'inquire about this domain', 'premium domain',
    'afternic', 'sedoparking', 'parkingcrew', 'hugedomains', 'godaddy', 'for sale',
    'related searches', 'sponsored listings', 'under construction', 'coming soon',
    'this page is parked', '/lander',
]

# ── Database ──────────────────────────────────────────────────────────────────
class DiscoveryDatabase:
    def __init__(self, db_path='discoveries.db'):
        self.db_path = db_path
        self._create_tables()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _create_tables(self):
        with self._conn() as conn:
            conn.execute('''CREATE TABLE IF NOT EXISTS discoveries (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                domain          TEXT UNIQUE,
                pattern         TEXT,
                site_type       TEXT,
                quality_score   INTEGER DEFAULT 0,
                discovery_time  TIMESTAMP,
                http_status     INTEGER,
                tld             TEXT,
                has_ssl         INTEGER DEFAULT 0,
                content_length  INTEGER DEFAULT 0,
                whois_created   TEXT,
                whois_updated   TEXT,
                whois_expires   TEXT,
                whois_registrar TEXT,
                http_last_mod   TEXT,
                http_server     TEXT
            )''')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_pattern ON discoveries(pattern)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_tld ON discoveries(tld)')
            # Migrate older DBs that are missing the extended columns
            existing = {row[1] for row in conn.execute('PRAGMA table_info(discoveries)')}
            for col, typedef in [
                ('whois_created',   'TEXT'),
                ('whois_updated',   'TEXT'),
                ('whois_expires',   'TEXT'),
                ('whois_registrar', 'TEXT'),
                ('http_last_mod',   'TEXT'),
                ('http_server',     'TEXT'),
            ]:
                if col not in existing:
                    conn.execute(f'ALTER TABLE discoveries ADD COLUMN {col} {typedef}')

    def add_discovery(self, d: dict):
        try:
            with self._conn() as conn:
                conn.execute('''INSERT OR REPLACE INTO discoveries
                    (domain, pattern, site_type, discovery_time, http_status, tld,
                     has_ssl, content_length, whois_created, whois_updated,
                     whois_expires, whois_registrar, http_last_mod, http_server)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                    (d.get('domain'), d.get('pattern'), d.get('type'),
                     d.get('timestamp'), d.get('http_status', 200),
                     d.get('tld', ''), d.get('has_ssl', 0),
                     d.get('content_length', 0), d.get('whois_created', ''),
                     d.get('whois_updated', ''), d.get('whois_expires', ''),
                     d.get('whois_registrar', ''), d.get('http_last_mod', ''),
                     d.get('http_server', '')))
        except sqlite3.IntegrityError:
            pass

    def get_statistics(self) -> dict:
        with self._conn() as conn:
            total = conn.execute('SELECT COUNT(*) FROM discoveries').fetchone()[0]
            top   = conn.execute(
                'SELECT pattern, COUNT(*) cnt FROM discoveries '
                'GROUP BY pattern ORDER BY cnt DESC LIMIT 8').fetchall()
            return {'total_discoveries': total, 'top_patterns': top}

    def get_all_for_training(self) -> List[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                'SELECT domain, pattern FROM discoveries LIMIT 2000').fetchall()
            return [{'domain': r['domain'], 'pattern': r['pattern']} for r in rows]


# ── WHOIS / Date Detection ────────────────────────────────────────────────────
class DateDetector:
    """Queries WHOIS and HTTP headers to extract domain dates."""

    WHOIS_CACHE: Dict[str, dict] = {}
    CACHE_TTL = timedelta(hours=2)

    @classmethod
    def lookup(cls, domain: str) -> dict:
        """Return dict with created, updated, expires, registrar — all strings."""
        base = domain.split('.')[0] + '.' + domain.split('.')[-1] if '.' in domain else domain
        now = datetime.utcnow()

        # Check in-memory cache
        if base in cls.WHOIS_CACHE:
            entry = cls.WHOIS_CACHE[base]
            if now - entry['_ts'] < cls.CACHE_TTL:
                return {k: v for k, v in entry.items() if k != '_ts'}

        result = {'created': '', 'updated': '', 'expires': '', 'registrar': ''}

        if WHOIS_AVAILABLE:
            try:
                w = python_whois.whois(base)
                result['created']   = cls._fmt(w.creation_date)
                result['updated']   = cls._fmt(w.updated_date)
                result['expires']   = cls._fmt(w.expiration_date)
                result['registrar'] = str(w.registrar or '').strip()[:60]
            except Exception:
                pass
        else:
            # Fallback: RDAP (Registration Data Access Protocol) — no library needed
            try:
                tld = base.rsplit('.', 1)[-1]
                rdap_url = f'https://rdap.org/domain/{urllib.parse.quote(base)}'
                req = urllib.request.Request(rdap_url,
                    headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
                with urllib.request.urlopen(req, timeout=6) as resp:
                    data = json.loads(resp.read().decode('utf-8', errors='ignore'))
                events = data.get('events', [])
                for e in events:
                    action = e.get('eventAction', '').lower()
                    date   = e.get('eventDate', '')[:10]
                    if action == 'registration':
                        result['created'] = date
                    elif action in ('last changed', 'last update', 'last updated'):
                        result['updated'] = date
                    elif action == 'expiration':
                        result['expires'] = date
                entities = data.get('entities', [])
                for ent in entities:
                    roles = [r.lower() for r in ent.get('roles', [])]
                    if 'registrar' in roles:
                        vcard = ent.get('vcardArray', [])
                        if vcard and len(vcard) > 1:
                            for item in vcard[1]:
                                if item[0] == 'fn':
                                    result['registrar'] = str(item[3])[:60]
                                    break
            except Exception:
                pass

        result['_ts'] = now
        cls.WHOIS_CACHE[base] = result
        return {k: v for k, v in result.items() if k != '_ts'}

    @staticmethod
    def _fmt(val) -> str:
        if val is None:
            return ''
        if isinstance(val, list):
            val = val[0]
        if isinstance(val, datetime):
            return val.strftime('%Y-%m-%d')
        return str(val)[:10]

    @classmethod
    def from_http_headers(cls, headers: dict) -> dict:
        """Extract date info from HTTP response headers."""
        result = {}
        lm = headers.get('Last-Modified') or headers.get('last-modified', '')
        if lm:
            try:
                from email.utils import parsedate_to_datetime
                dt = parsedate_to_datetime(lm)
                result['http_last_mod'] = dt.strftime('%Y-%m-%d')
            except Exception:
                result['http_last_mod'] = lm[:16]
        result['http_server'] = (headers.get('Server') or
                                 headers.get('server', ''))[:50]
        return result


# ── Connection Manager ────────────────────────────────────────────────────────
class ConnectionManager:
    def __init__(self):
        if REQUESTS_AVAILABLE:
            self.session = requests.Session()
            retry = Retry(total=2, backoff_factor=0.3,
                          status_forcelist=[500, 502, 503, 504])
            adapter = HTTPAdapter(max_retries=retry,
                                  pool_connections=20, pool_maxsize=200)
            self.session.mount('http://', adapter)
            self.session.mount('https://', adapter)
            self.use_requests = True
        else:
            self.use_requests = False

    def head(self, url: str, timeout=4) -> Optional[object]:
        """Fast HEAD request — returns response or None."""
        headers = {'User-Agent': 'Mozilla/5.0 (compatible; WebExplorer/2.0)'}
        try:
            if self.use_requests:
                return self.session.head(url, timeout=timeout, headers=headers,
                                         allow_redirects=True)
        except Exception:
            return None

    def get(self, url: str, timeout=6, max_bytes=8000) -> Optional[object]:
        headers = {'User-Agent': 'Mozilla/5.0 (compatible; WebExplorer/2.0)'}
        try:
            if self.use_requests:
                return self.session.get(url, timeout=timeout, headers=headers,
                                        allow_redirects=True, stream=True)
            else:
                req = urllib.request.Request(url, headers=headers)
                return urllib.request.urlopen(req, timeout=timeout)
        except Exception:
            return None

    def get_text(self, url: str, timeout=6, max_bytes=8000) -> Tuple[str, str, int, dict]:
        """Returns (content_text, final_url, status_code, headers)."""
        headers = {'User-Agent': 'Mozilla/5.0 (compatible; WebExplorer/2.0)'}
        try:
            if self.use_requests:
                r = self.session.get(url, timeout=timeout, headers=headers,
                                     allow_redirects=True, stream=True)
                content = ''
                for chunk in r.iter_content(chunk_size=max_bytes, decode_unicode=True):
                    content += chunk if isinstance(chunk, str) else chunk.decode('utf-8', errors='ignore')
                    if len(content) >= max_bytes:
                        break
                return content.lower(), r.url, r.status_code, dict(r.headers)
            else:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    content = resp.read(max_bytes).decode('utf-8', errors='ignore')
                    return content.lower(), resp.geturl(), resp.getcode(), dict(resp.headers)
        except urllib.error.HTTPError as e:
            return '', url, e.code, {}
        except Exception:
            return '', url, 0, {}

    def close(self):
        if self.use_requests and hasattr(self, 'session'):
            self.session.close()


# ── DNS Cache ─────────────────────────────────────────────────────────────────
_DNS_CACHE: Dict[str, Tuple[Optional[str], datetime]] = {}
_DNS_TTL = timedelta(minutes=45)


def cached_dns_lookup(domain: str) -> Tuple[Optional[str], bool]:
    now = datetime.now()
    if domain in _DNS_CACHE:
        ip, ts = _DNS_CACHE[domain]
        if now - ts < _DNS_TTL:
            return ip, True
    try:
        ip = socket.gethostbyname(domain)
        _DNS_CACHE[domain] = (ip, now)
        return ip, False
    except socket.gaierror:
        _DNS_CACHE[domain] = (None, now)
        return None, False


# ── Filter Rules ──────────────────────────────────────────────────────────────
class FilterRules:
    def __init__(self):
        self.blocked_words: set = set()
        self.allowed_tlds: List[str] = TLD_LIST[:]
        self.min_length = 3
        self.max_length = 22
        self.required_patterns: List[str] = []
        self.excluded_patterns: List[str] = []
        self.use_custom_rules = False

    def should_skip(self, domain: str) -> bool:
        if not self.use_custom_rules:
            return False
        tld_ok = any(domain.endswith(t) for t in self.allowed_tlds)
        if not tld_ok:
            return True
        base = domain.split('.')[0]
        if not (self.min_length <= len(base) <= self.max_length):
            return True
        if any(w in base for w in self.blocked_words):
            return True
        for pat in self.excluded_patterns:
            if re.search(pat, base):
                return True
        if self.required_patterns:
            if not any(re.search(p, base) for p in self.required_patterns):
                return True
        return False


# ── Markov Chain Generator ────────────────────────────────────────────────────
class MarkovGenerator:
    """Char-level Markov chain trained on successful domain base-names."""

    def __init__(self, order: int = 2):
        self.order = order
        self.chain: Dict[str, List[str]] = defaultdict(list)
        self.starts: List[str] = []
        self.trained = False

    def train(self, domains: List[str]):
        self.chain.clear()
        self.starts.clear()
        for domain in domains:
            base = re.sub(r'\.[^.]+$', '', domain)  # strip TLD
            base = re.sub(r'[^a-z0-9]', '', base.lower())
            if len(base) < self.order + 1:
                continue
            self.starts.append(base[:self.order])
            for i in range(len(base) - self.order):
                key = base[i:i + self.order]
                nxt = base[i + self.order]
                self.chain[key].append(nxt)
        self.trained = bool(self.starts)

    def generate(self, min_len=4, max_len=12) -> Optional[str]:
        if not self.trained or not self.starts:
            return None
        start = random.choice(self.starts)
        result = start
        for _ in range(max_len - self.order):
            key = result[-self.order:]
            if key not in self.chain:
                break
            nxt = random.choice(self.chain[key])
            result += nxt
            if len(result) >= min_len and random.random() < 0.15:
                break
        return result if len(result) >= min_len else None


# ── ML Pattern Learner ────────────────────────────────────────────────────────
class PatternLearner:
    def __init__(self):
        self.enabled = SKLEARN_AVAILABLE
        if not self.enabled:
            return
        self.vectorizer = TfidfVectorizer(analyzer='char', ngram_range=(1, 3),
                                          max_features=500)
        self.classifier = RandomForestClassifier(n_estimators=50, max_depth=10,
                                                 random_state=42)
        self.training_data: List[dict] = []
        self.is_trained = False

    def add_sample(self, domain: str, pattern: str):
        if self.enabled:
            self.training_data.append({'domain': domain, 'pattern': pattern})

    def train(self) -> bool:
        if not self.enabled or len(self.training_data) < 10:
            return False
        try:
            domains  = [d['domain']  for d in self.training_data]
            patterns = [d['pattern'] for d in self.training_data]
            X = self.vectorizer.fit_transform(domains)
            self.classifier.fit(X, patterns)
            self.is_trained = True
            return True
        except Exception:
            return False

    def suggest(self, domain: str) -> Optional[str]:
        if not (self.enabled and self.is_trained):
            return None
        try:
            X = self.vectorizer.transform([domain])
            probs = self.classifier.predict_proba(X)[0]
            best_idx = int(probs.argmax())
            if probs[best_idx] > 0.6:
                return self.classifier.classes_[best_idx]
        except Exception:
            pass
        return None


# ── Main Explorer Engine ──────────────────────────────────────────────────────
class LinguisticAnnealingExplorer:
    """
    Adaptive website explorer with 22 generation strategies, parallel batch
    checking, WHOIS date retrieval, and Markov chain reinforcement.
    """

    def __init__(self, gui_callback=None, target_sites=10, num_workers=12):
        self.attempts = 0
        self.dns_successes = 0
        self.http_successes = 0
        self.success_history: List[dict] = []
        self.failures_at_current_length = 0
        self.dns_cache_hits = 0

        self.gui_callback = gui_callback
        self.running = False
        self.paused = False
        self.target_sites = target_sites
        self.num_workers = num_workers
        self.collected_sites: List[dict] = []
        self._lock = threading.Lock()

        self.connection_manager = ConnectionManager()
        self.filter_rules = FilterRules()
        self.database = DiscoveryDatabase()
        self.markov = MarkovGenerator(order=2)
        self.pattern_learner = PatternLearner()
        self.ml_enabled = False

        # Seed keywords provided by user for keyword-seeded search
        self.seed_keywords: List[str] = []

        self.executor = ThreadPoolExecutor(max_workers=self.num_workers)

        self.blacklist = [
            'sedo.com', 'godaddy.com', 'afternic.com', 'hugedomains.com',
            'parkingcrew.com', 'bodis.com', 'domainwebcenter.com',
        ]

        # Generation patterns with adaptive weights
        self.patterns = [
            {'name': 'word_number',        'weight': 0.10, 'func': self.gen_word_number},
            {'name': 'two_words',           'weight': 0.09, 'func': self.gen_two_words},
            {'name': 'brand_style',         'weight': 0.08, 'func': self.gen_brand_style},
            {'name': 'startup_name',        'weight': 0.08, 'func': self.gen_startup_name},
            {'name': 'tech_term',           'weight': 0.07, 'func': self.gen_tech_term},
            {'name': 'syllable_pattern',    'weight': 0.06, 'func': self.gen_syllable_pattern},
            {'name': 'industry_term',       'weight': 0.06, 'func': self.gen_industry_term},
            {'name': 'portmanteau',         'weight': 0.05, 'func': self.gen_portmanteau},
            {'name': 'geographic',          'weight': 0.05, 'func': self.gen_geographic},
            {'name': 'person_name',         'weight': 0.04, 'func': self.gen_person_name},
            {'name': 'word_mashup',         'weight': 0.04, 'func': self.gen_word_mashup},
            {'name': 'markov_chain',        'weight': 0.04, 'func': self.gen_markov_chain},
            {'name': 'pop_culture',         'weight': 0.04, 'func': self.gen_pop_culture},
            {'name': 'alliteration',        'weight': 0.03, 'func': self.gen_alliteration},
            {'name': 'keyword_seeded',      'weight': 0.03, 'func': self.gen_keyword_seeded},
            {'name': 'phonetic_hash',       'weight': 0.03, 'func': self.gen_phonetic_hash},
            {'name': 'consonant_cluster',   'weight': 0.03, 'func': self.gen_consonant_cluster},
            {'name': 'acronym_style',       'weight': 0.02, 'func': self.gen_acronym},
            {'name': 'vowel_drop',          'weight': 0.02, 'func': self.gen_vowel_drop},
            {'name': 'prefix_suffix',       'weight': 0.02, 'func': self.gen_prefix_suffix},
            {'name': 'numeric_insertion',   'weight': 0.01, 'func': self.gen_numeric_insertion},
            {'name': 'random_alnum',        'weight': 0.01, 'func': self.gen_random_alnum},
        ]
        self.pattern_stats = {p['name']: {'attempts': 0, 'successes': 0}
                               for p in self.patterns}
        # Snapshot of original weights — used by GUI to reset before applying a mode
        self._base_weights = {p['name']: p['weight'] for p in self.patterns}

    # ── Generation Methods ─────────────────────────────────────────────────────
    def gen_word_number(self) -> str:
        word = random.choice(COMMON_WORDS)
        n = random.choice([
            str(random.randint(1995, 2025)),
            str(random.randint(1, 99)),
            str(random.randint(100, 999)),
        ])
        return word + n

    def gen_two_words(self) -> str:
        w1 = random.choice(COMMON_WORDS)
        w2 = random.choice(COMMON_WORDS)
        sep = random.choice(['', '', '', '-'])
        return w1 + sep + w2

    def gen_brand_style(self) -> str:
        word = random.choice(COMMON_WORDS)
        style = random.randint(1, 3)
        if style == 1:
            return random.choice(STARTUP_PREFIXES) + word
        elif style == 2:
            return word + random.choice(STARTUP_SUFFIXES)
        return word[:random.randint(3, max(3, len(word)))] + random.choice(STARTUP_SUFFIXES)

    def gen_startup_name(self) -> str:
        """Modern startup naming: short, punchy, often with dropped vowels."""
        word = random.choice(COMMON_WORDS)
        style = random.randint(1, 4)
        if style == 1:  # camel-ish portmanteau
            return random.choice(STARTUP_PREFIXES) + word.capitalize()
        elif style == 2:  # -ly / -ify suffix
            return word + random.choice(['ly', 'ify', 'ai', 'co', 'hq'])
        elif style == 3:  # repeated consonant trick (Fiverr, Upwork style)
            return word + random.choice(['r', 'rr', 'hub', 'up'])
        else:
            return random.choice(STARTUP_PREFIXES) + random.choice(COMMON_WORDS[:50])

    def gen_tech_term(self) -> str:
        prefixes = ['byte', 'bit', 'data', 'code', 'cloud', 'net', 'web', 'tech',
                    'digi', 'cyber', 'info', 'app', 'dev', 'hash', 'node', 'stack']
        suffixes = ['hub', 'lab', 'link', 'sync', 'stack', 'base', 'node', 'core',
                    'flow', 'wave', 'stream', 'port', 'grid', 'mesh', 'io', 'ai']
        if random.random() > 0.5:
            return random.choice(prefixes) + random.choice(suffixes)
        return random.choice(prefixes) + str(random.randint(1, 365))

    def gen_syllable_pattern(self) -> str:
        vowels = 'aeiou'
        consonants = 'bcdfghjklmnpqrstvwxyz'
        patterns = ['CVCV', 'CVCCV', 'VCVC', 'CVCVC', 'CVVCV']
        pat = random.choice(patterns)
        result = ''.join(random.choice(vowels) if c == 'V' else random.choice(consonants)
                         for c in pat)
        if random.random() > 0.4:
            result += str(random.randint(1, 999))
        return result

    def gen_industry_term(self) -> str:
        term = random.choice(INDUSTRY_TERMS)
        if random.random() > 0.5:
            word = random.choice(COMMON_WORDS)
            sep  = random.choice(['', '-'])
            return (term + sep + word) if random.random() > 0.5 else (word + sep + term)
        return term + random.choice(['', 'hq', 'pro', 'io', 'ai', 'co'])

    def gen_portmanteau(self) -> str:
        """Blend two words naturally at vowel/consonant boundaries."""
        w1 = random.choice(COMMON_WORDS)
        w2 = random.choice(COMMON_WORDS)
        cut1 = max(2, len(w1) // 2 + random.randint(-1, 1))
        cut2 = max(2, len(w2) // 2 + random.randint(-1, 1))
        return w1[:cut1] + w2[cut2:]

    def gen_geographic(self) -> str:
        geo  = random.choice(GEOGRAPHIC_WORDS)
        word = random.choice(COMMON_WORDS)
        sep  = random.choice(['', '-', ''])
        if random.random() > 0.5:
            return geo + sep + word
        return word + sep + geo

    def gen_person_name(self) -> str:
        first = random.choice(FIRST_NAMES)
        last  = random.choice(LAST_NAMES)
        style = random.randint(1, 4)
        if style == 1:
            return first + last
        elif style == 2:
            return first + '-' + last
        elif style == 3:
            return first[0] + last
        return first + last[0] + str(random.randint(10, 99))

    def gen_word_mashup(self) -> str:
        w1 = random.choice(COMMON_WORDS)
        w2 = random.choice(COMMON_WORDS)
        cut1 = random.randint(2, min(4, len(w1)))
        cut2 = random.randint(2, min(4, len(w2)))
        return w1[:cut1] + w2[-cut2:]

    def gen_markov_chain(self) -> str:
        if self.markov.trained:
            result = self.markov.generate(min_len=4, max_len=12)
            if result:
                return result
        # Fallback to syllable pattern
        return self.gen_syllable_pattern()

    def gen_pop_culture(self) -> str:
        word = random.choice(POP_CULTURE)
        if random.random() > 0.5:
            return word + random.choice(STARTUP_SUFFIXES[:8])
        return random.choice(STARTUP_PREFIXES[:10]) + word

    def gen_alliteration(self) -> str:
        """Both parts start with the same letter."""
        letter = random.choice('bcdfghjklmnprstw')
        same_start = [w for w in COMMON_WORDS if w.startswith(letter)]
        if len(same_start) >= 2:
            w1, w2 = random.sample(same_start, 2)
            return w1 + w2
        return self.gen_two_words()

    def gen_keyword_seeded(self) -> str:
        """Use user-supplied seed keywords as base."""
        if self.seed_keywords:
            seed = random.choice(self.seed_keywords).lower().strip()
            style = random.randint(1, 3)
            if style == 1:
                return seed + random.choice(STARTUP_SUFFIXES)
            elif style == 2:
                return random.choice(STARTUP_PREFIXES) + seed
            else:
                return seed + str(random.randint(1, 999))
        return self.gen_brand_style()

    def gen_phonetic_hash(self) -> str:
        phonemes = ['sh', 'ch', 'th', 'ph', 'tr', 'br', 'gr', 'cr', 'pr', 'fr',
                    'dr', 'str', 'gl', 'fl', 'sl', 'sp', 'st', 'bl', 'cl', 'pl']
        vowels = 'aeiou'
        result = random.choice(phonemes)
        for _ in range(random.randint(1, 3)):
            result += random.choice(vowels)
            if random.random() > 0.5:
                result += random.choice(phonemes)
        if random.random() > 0.4:
            result += str(random.randint(1, 999))
        return result

    def gen_consonant_cluster(self) -> str:
        consonants = 'bcdfghjklmnpqrstvwxyz'
        vowels = 'aeiou'
        length = random.randint(4, 8)
        return ''.join(random.choice(vowels) if i % 3 == 1
                       else random.choice(consonants)
                       for i in range(length))

    def gen_acronym(self) -> str:
        length = random.randint(2, 5)
        acronym = ''.join(random.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ')
                          for _ in range(length)).lower()
        if random.random() > 0.5:
            acronym += str(random.randint(1, 99))
        return acronym

    def gen_vowel_drop(self) -> str:
        """Startup-style vowel removal: 'Flickr', 'Tumblr', 'fiverr'."""
        word = random.choice(COMMON_WORDS)
        if len(word) <= 3:
            return word + random.choice(['r', 'rr', 'io'])
        # Drop random vowels to make it look startup-y
        vowels = set('aeiou')
        result = word[0]  # keep first char
        for ch in word[1:]:
            if ch in vowels and random.random() > 0.45:
                continue
            result += ch
        if len(result) < 3:
            result = word
        return result + random.choice(['r', '', 'io', 'ly', ''])

    def gen_prefix_suffix(self) -> str:
        prefixes = ['e', 'i', 'u', 'my', 'go', 'get', 'the', 'pro', 'ex', 're', 'de']
        suffixes = ['er', 'ly', 'ed', 'tion', 'able', 'ment', 'ness', 'ful', 'ize']
        word = random.choice(COMMON_WORDS)
        if random.random() > 0.5:
            word = random.choice(prefixes) + word
        if random.random() > 0.5:
            word = word + random.choice(suffixes)
        return word

    def gen_numeric_insertion(self) -> str:
        word = random.choice(COMMON_WORDS)
        if len(word) > 3:
            pos = random.randint(1, len(word) - 1)
            return word[:pos] + str(random.randint(0, 9)) + word[pos:]
        return word + str(random.randint(10, 99))

    def gen_random_alnum(self) -> str:
        length = random.randint(5, 10)
        return ''.join(random.choices('abcdefghijklmnopqrstuvwxyz0123456789',
                                      k=length))

    # ── Core Engine ────────────────────────────────────────────────────────────
    def generate_candidate(self) -> Tuple[str, str]:
        self.attempts += 1

        # Adaptive weight update every 80 attempts
        if self.attempts % 80 == 0:
            self._adjust_weights()

        # ML override
        if self.ml_enabled and self.pattern_learner.is_trained:
            chosen = self._ml_choose()
        else:
            chosen = random.choices(self.patterns,
                                    weights=[p['weight'] for p in self.patterns],
                                    k=1)[0]

        candidate = chosen['func']()
        self.pattern_stats[chosen['name']]['attempts'] += 1

        tld    = random.choices(TLD_LIST, TLD_WEIGHTS, k=1)[0]
        domain = candidate.lower() + tld
        return domain, chosen['name']

    def _ml_choose(self):
        chosen = random.choices(self.patterns,
                                weights=[p['weight'] for p in self.patterns],
                                k=1)[0]
        tld    = random.choices(TLD_LIST, TLD_WEIGHTS, k=1)[0]
        probe  = chosen['func']().lower() + tld
        suggestion = self.pattern_learner.suggest(probe)
        if suggestion and suggestion != chosen['name']:
            for p in self.patterns:
                if p['name'] == suggestion:
                    return p
        return chosen

    def _adjust_weights(self):
        """Boost weights of recently successful patterns."""
        recent = self.success_history[-20:]
        for s in recent:
            pname = s['pattern']
            for p in self.patterns:
                if p['name'] == pname:
                    p['weight'] *= 1.12
        total = sum(p['weight'] for p in self.patterns)
        for p in self.patterns:
            p['weight'] = max(0.005, min(0.5, p['weight'] / total))
        total = sum(p['weight'] for p in self.patterns)
        for p in self.patterns:
            p['weight'] /= total

    def check_dns(self, domain: str) -> bool:
        ip, cached = cached_dns_lookup(domain)
        if cached:
            self.dns_cache_hits += 1
        return ip is not None

    def check_http(self, domain: str) -> Tuple[bool, str, dict]:
        """Returns (success, site_type, header_dates)."""
        url = f'http://{domain}'
        content, final_url, status, resp_headers = \
            self.connection_manager.get_text(url, timeout=6, max_bytes=8000)

        if status == 0:
            return False, 'no-http', {}

        header_dates = DateDetector.from_http_headers(resp_headers)

        # Check for parking/sale redirects
        final_lower = final_url.lower()
        for pd in PARKING_DOMAINS:
            if pd in final_lower:
                return True, 'parked/for-sale', header_dates

        for kw in SALE_KEYWORDS:
            if kw in final_lower or kw in content:
                return True, 'parked/for-sale', header_dates

        if status in (403, 401):
            return True, 'restricted', header_dates
        if status == 404:
            return True, '404-page', header_dates
        if 200 <= status < 400:
            return True, 'active', header_dates
        return True, f'http-{status}', header_dates

    def _check_domain_worker(self, domain: str, pattern: str) -> Optional[dict]:
        """Worker function: DNS + HTTP check, returns discovery dict or None."""
        if any(bl in domain for bl in self.blacklist):
            return None
        if self.filter_rules.should_skip(domain):
            return None
        if not self.check_dns(domain):
            return None
        self.dns_successes += 1

        http_ok, site_type, header_dates = self.check_http(domain)
        if not http_ok:
            return None

        self.http_successes += 1
        return {
            'domain': domain,
            'pattern': pattern,
            'type': site_type,
            'timestamp': datetime.now().isoformat(),
            'attempt': self.attempts,
            'http_status': 200,
            'tld': domain.rsplit('.', 1)[-1],
            'has_ssl': 0,
            'content_length': 0,
            'whois_created': '',
            'whois_updated': '',
            'whois_expires': '',
            'whois_registrar': '',
            'http_last_mod': header_dates.get('http_last_mod', ''),
            'http_server':   header_dates.get('http_server', ''),
        }

    def explore_batch(self, batch_size: int = 30):
        """Generate a batch of candidates and check them in parallel."""
        if not self.running or self.paused:
            return

        # Generate batch
        candidates = [self.generate_candidate() for _ in range(batch_size)]

        # Notify GUI of current domain (show last generated)
        if self.gui_callback and candidates:
            last_domain, last_pattern = candidates[-1]
            self.gui_callback('attempt', {
                'domain': last_domain,
                'pattern': last_pattern,
                'attempts': self.attempts,
                'batch_size': batch_size,
            })

        futures = {
            self.executor.submit(self._check_domain_worker, d, p): (d, p)
            for d, p in candidates
        }

        for future in as_completed(futures, timeout=15):
            if not self.running:
                break
            try:
                result = future.result(timeout=0.1)
            except Exception:
                result = None

            if result:
                domain  = result['domain']
                pattern = result['pattern']
                self.success_history.append(result)
                self.pattern_stats[pattern]['successes'] += 1
                self.pattern_learner.add_sample(domain, pattern)

                # Retrain Markov every 15 successes
                if len(self.success_history) % 15 == 0:
                    domains = [s['domain'] for s in self.success_history]
                    self.markov.train(domains)

                self._log_success(result)
                self.database.add_discovery(result)

                with self._lock:
                    if len(self.collected_sites) < self.target_sites:
                        self.collected_sites.append(result)
                        if self.gui_callback:
                            self.gui_callback('success', result)
                        if len(self.collected_sites) >= self.target_sites:
                            if self.gui_callback:
                                self.gui_callback('target_reached',
                                                  list(self.collected_sites))
                            self.running = False

                # Log to GUI
                if self.gui_callback:
                    self.gui_callback('activity', {
                        'domain': domain,
                        'found': True,
                        'type': result['type'],
                    })
            else:
                domain, _ = futures[future]
                if self.gui_callback:
                    self.gui_callback('activity', {'domain': domain, 'found': False})

        if self.gui_callback and self.attempts % 30 == 0:
            self.gui_callback('stats', self.get_stats())

    def fetch_whois_async(self, discovery: dict, callback):
        """Fetch WHOIS in background and call callback(updated_discovery)."""
        def _fetch():
            dates = DateDetector.lookup(discovery['domain'])
            discovery.update({
                'whois_created':   dates.get('created', ''),
                'whois_updated':   dates.get('updated', ''),
                'whois_expires':   dates.get('expires', ''),
                'whois_registrar': dates.get('registrar', ''),
            })
            self.database.add_discovery(discovery)
            callback(discovery)
        threading.Thread(target=_fetch, daemon=True).start()

    def stop(self):
        self.running = False

    def pause(self):
        self.paused = True

    def resume(self):
        self.paused = False

    def reset_collection(self):
        self.collected_sites = []
        self.http_successes = 0
        self.dns_successes = 0

    def get_stats(self) -> dict:
        dns_r  = (self.dns_successes  / max(1, self.attempts)) * 100
        http_r = (self.http_successes / max(1, self.attempts)) * 100
        return {
            'attempts':      self.attempts,
            'dns_successes': self.dns_successes,
            'http_successes':self.http_successes,
            'dns_rate':      dns_r,
            'http_rate':     http_r,
            'failure_streak':self.failures_at_current_length,
            'patterns':      self.patterns,
            'pattern_stats': self.pattern_stats,
            'dns_cache_size':len(_DNS_CACHE),
            'dns_cache_hits':self.dns_cache_hits,
        }

    def cleanup(self):
        self.connection_manager.close()
        self.executor.shutdown(wait=False)

    def _log_success(self, info: dict):
        try:
            try:
                with open('website_discoveries.json', 'r', encoding='utf-8') as f:
                    log = json.load(f)
            except FileNotFoundError:
                log = []
            log.append(info)
            with open('website_discoveries.json', 'w', encoding='utf-8') as f:
                json.dump(log[-500:], f, indent=2)
        except Exception:
            pass


# ── Screenshot Capture ───────────────────────────────────────────────────────
class ScreenshotCapture:
    """Singleton headless-Chrome screenshot helper. Gracefully no-ops if
    selenium or Pillow are unavailable."""
    _driver = None
    _lock   = threading.Lock()

    @classmethod
    def _get_driver(cls):
        if cls._driver is not None:
            return cls._driver
        if not SELENIUM_AVAILABLE:
            return None
        try:
            from selenium.webdriver.chrome.options import Options
            opts = Options()
            opts.add_argument('--headless=new')
            opts.add_argument('--no-sandbox')
            opts.add_argument('--disable-dev-shm-usage')
            opts.add_argument('--disable-gpu')
            opts.add_argument('--window-size=920,560')
            opts.add_argument('--hide-scrollbars')
            opts.add_argument('--log-level=3')
            opts.add_experimental_option('excludeSwitches', ['enable-logging'])
            cls._driver = webdriver.Chrome(options=opts)
            cls._driver.set_page_load_timeout(14)
        except Exception:
            cls._driver = None
        return cls._driver

    @classmethod
    def capture(cls, url: str, thumb_w: int = 420, thumb_h: int = 158):
        """Return an ImageTk.PhotoImage thumbnail, or None on any failure."""
        if not (SELENIUM_AVAILABLE and PIL_AVAILABLE):
            return None
        with cls._lock:
            try:
                driver = cls._get_driver()
                if driver is None:
                    return None
                driver.get(url)
                time.sleep(1.8)
                png_data = driver.get_screenshot_as_png()
                img = Image.open(io.BytesIO(png_data))
                img = img.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
                return ImageTk.PhotoImage(img)
            except Exception:
                # Reset driver so next call retries fresh
                try:
                    if cls._driver:
                        cls._driver.quit()
                except Exception:
                    pass
                cls._driver = None
                return None

    @classmethod
    def cleanup(cls):
        if cls._driver:
            try:
                cls._driver.quit()
            except Exception:
                pass
            cls._driver = None


# ── Dork query templates (placeholder {d} = domain) ─────────────────────────
DORK_QUERIES = [
    ('🌐 All indexed pages',     'site:{d}'),
    ('📄 PDF files',             'site:{d} filetype:pdf'),
    ('📝 Office docs',           'site:{d} filetype:doc OR filetype:xls OR filetype:ppt'),
    ('🔐 Login pages',           'site:{d} inurl:login'),
    ('⚙ Admin panels',          'site:{d} inurl:admin'),
    ('📂 Directory listings',    'site:{d} "index of /"'),
    ('🔧 Config files',          'site:{d} ext:conf OR ext:cfg OR ext:ini'),
    ('💾 Backup files',          'site:{d} ext:bak OR ext:old OR inurl:backup'),
    ('📤 Upload pages',          'site:{d} inurl:upload'),
    ('🗄 SQL dumps',             'site:{d} ext:sql'),
    ('🔑 .env files',            'site:{d} ext:env'),
    ('📋 Log files',             'site:{d} ext:log'),
    ('🔌 API endpoints',         'site:{d} inurl:api OR inurl:v1 OR inurl:v2'),
    ('🐘 WordPress admin',       'site:{d} inurl:wp-admin OR inurl:wp-login'),
    ('💉 phpinfo pages',         'site:{d} inurl:phpinfo'),
    ('📧 Email addresses',       'site:{d} intext:"@{d}"'),
    ('🗜 Exposed .git',          'site:{d} inurl:.git'),
    ('📦 package.json',          'site:{d} inurl:package.json'),
    ('🔗 Subdomains',            'site:*.{d} -www'),
    ('💿 Cached version',        'cache:{d}'),
]

# ── GUI ───────────────────────────────────────────────────────────────────────
class ExplorerGUI:
    # ── Palette ──
    C = {
        'bg':           '#1C2333',
        'panel':        '#242B3D',
        'panel_light':  '#2D364F',
        'border':       '#3A4560',
        'border_glow':  '#4A6090',
        'accent':       '#4F8EF7',
        'accent_h':     '#6BA8FF',
        'accent_dim':   '#3A6ED0',
        'teal':         '#3FC4D8',
        'teal_h':       '#5ADAF0',
        'green':        '#4DC97A',
        'green_h':      '#65E090',
        'amber':        '#F5A524',
        'amber_h':      '#FFB845',
        'red':          '#E85C72',
        'red_h':        '#FF7A95',
        'text':         '#E4EAF6',
        'text_dim':     '#8A97B4',
        'text_faint':   '#5A6888',
        'badge_active': '#1E3A2A',
        'badge_parked': '#3A2A10',
        'badge_error':  '#3A1520',
        'badge_rest':   '#1A2A3A',
        'success_bg':   '#1A3025',
        'fail_bg':      '#2A1520',
    }

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title('Website Explorer Pro v2.0')
        self.root.configure(bg=self.C['bg'])
        self.root.attributes('-fullscreen', True)
        self.root.bind('<F11>', lambda e: self.root.attributes(
            '-fullscreen', not self.root.attributes('-fullscreen')))
        self.root.bind('<Escape>', lambda e: self.root.attributes('-fullscreen', False))

        # Load BG image if present
        self._bg_label = None
        self._load_background()

        # State
        self.target_var      = tk.IntVar(value=5)
        self.speed_var       = tk.StringVar(value='0.05')
        self.workers_var     = tk.IntVar(value=12)
        self.batch_var       = tk.IntVar(value=20)
        self.whois_var       = tk.BooleanVar(value=True)
        self.mode_var        = tk.StringVar(value='Adaptive')
        self.seed_var        = tk.StringVar(value='')
        self.filter_var      = tk.BooleanVar(value=False)
        self.ml_enabled_var  = tk.BooleanVar(value=False)

        self.tld_vars: Dict[str, tk.BooleanVar] = {}
        self.favorites: List[str] = []
        self.explorer: Optional[LinguisticAnnealingExplorer] = None
        self.explorer_thread: Optional[threading.Thread] = None
        self.start_time: Optional[float] = None
        self._activity_queue: deque = deque(maxlen=400)
        self._card_screenshots: Dict[str, object] = {}  # keep PhotoImage refs alive
        self._dork_sections: Dict[str, dict] = {}  # domain -> section state

        self._build_explorer()
        self._configure_styles()
        self._build_ui()
        self._setup_shortcuts()
        self._load_session()
        self._start_periodic_updates()

    def _load_background(self):
        for fname in ['windows_xp_original-t2.jpg', 'background.jpg', 'bg.jpg']:
            try:
                from PIL import Image, ImageTk
                img = Image.open(fname)
                sw  = self.root.winfo_screenwidth()
                sh  = self.root.winfo_screenheight()
                img = img.resize((int(sw * 1.1), int(sh * 1.1)),
                                  Image.Resampling.LANCZOS)
                self._bg_photo = ImageTk.PhotoImage(img)
                lbl = tk.Label(self.root, image=self._bg_photo, bg=self.C['bg'])
                lbl.place(x=0, y=0, relwidth=1, relheight=1)
                lbl.lower()
                self._bg_label = lbl
                break
            except Exception:
                pass

    def _build_explorer(self):
        self.explorer = LinguisticAnnealingExplorer(
            gui_callback=self._on_event,
            target_sites=self.target_var.get(),
            num_workers=self.workers_var.get(),
        )

    # ── Style ──────────────────────────────────────────────────────────────────
    def _configure_styles(self):
        s = ttk.Style()
        try:
            s.theme_use('clam')
        except Exception:
            pass

        s.configure('TCombobox',
                    fieldbackground=self.C['panel_light'],
                    background=self.C['panel_light'],
                    foreground=self.C['text'],
                    arrowcolor=self.C['accent'],
                    borderwidth=0, relief='flat')
        s.map('TCombobox',
              fieldbackground=[('readonly', self.C['panel_light'])],
              foreground=[('readonly', self.C['text'])])

        try:
            s.layout('V.TScrollbar', s.layout('Vertical.TScrollbar'))
        except Exception:
            pass
        s.configure('V.TScrollbar',
                    background=self.C['panel'],
                    troughcolor=self.C['bg'],
                    borderwidth=0,
                    arrowcolor=self.C['border_glow'])
        s.map('V.TScrollbar',
              background=[('active', self.C['border_glow'])])

        s.configure('TProgressbar',
                    background=self.C['accent'],
                    troughcolor=self.C['panel'],
                    borderwidth=0,
                    thickness=6)

    # ── Main UI Layout ─────────────────────────────────────────────────────────
    def _build_ui(self):
        root = self.root

        # ── Top bar
        topbar = tk.Frame(root, bg=self.C['panel'], height=54)
        topbar.pack(fill=tk.X, side=tk.TOP)
        topbar.pack_propagate(False)
        self._build_topbar(topbar)

        # ── Status bar at bottom
        self._statusbar_var = tk.StringVar(value='Ready')
        statusbar = tk.Frame(root, bg=self.C['panel'], height=26)
        statusbar.pack(fill=tk.X, side=tk.BOTTOM)
        statusbar.pack_propagate(False)
        tk.Label(statusbar, textvariable=self._statusbar_var,
                 bg=self.C['panel'], fg=self.C['text_dim'],
                 font=('Segoe UI', 8), anchor='w').pack(side=tk.LEFT, padx=12)
        self._rate_var = tk.StringVar(value='')
        tk.Label(statusbar, textvariable=self._rate_var,
                 bg=self.C['panel'], fg=self.C['teal'],
                 font=('Segoe UI', 8, 'bold'), anchor='e').pack(side=tk.RIGHT, padx=12)

        # ── Progress bar
        self._progress_var = tk.DoubleVar(value=0.0)
        pb = ttk.Progressbar(root, variable=self._progress_var,
                              maximum=100, style='TProgressbar', length=100)
        pb.pack(fill=tk.X, side=tk.BOTTOM, padx=0, pady=0)

        # ── Main columns
        body = tk.Frame(root, bg=self.C['bg'])
        body.pack(fill=tk.BOTH, expand=True)

        # Left sidebar
        left = tk.Frame(body, bg=self.C['bg'], width=220)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(8, 4), pady=8)
        left.pack_propagate(False)
        self._build_control_panel(left)
        self._build_filter_panel(left)

        # Center columns
        center = tk.Frame(body, bg=self.C['bg'])
        center.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4, pady=8)

        center_left = tk.Frame(center, bg=self.C['bg'])
        center_left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 4))
        center_right = tk.Frame(center, bg=self.C['bg'])
        center_right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(4, 0))

        self._build_preview_panel(center_left)
        self._build_discoveries_panel(center_left)
        self._build_activity_panel(center_right)
        self._build_dork_panel(center_right)

        # Right sidebar — patterns + saves
        right = tk.Frame(body, bg=self.C['bg'], width=480)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(4, 8), pady=8)
        right.pack_propagate(False)
        self._build_patterns_panel(right)
        self._build_saves_panel(right)

    # ── Top Bar ────────────────────────────────────────────────────────────────
    def _build_topbar(self, parent):
        tk.Label(parent, text='🌐 Website Explorer Pro',
                 bg=self.C['panel'], fg=self.C['text'],
                 font=('Segoe UI', 14, 'bold')).pack(side=tk.LEFT, padx=16, pady=8)

        tk.Label(parent, text='v2.0',
                 bg=self.C['panel'], fg=self.C['accent'],
                 font=('Segoe UI', 9)).pack(side=tk.LEFT, pady=8)

        # Right items
        self._btn(parent, '❓ Help',    self._show_help,        self.C['panel_light'],
                  self.C['border_glow'], side='right', padx=(4, 16))
        self._btn(parent, '💾 Export ▾', self._show_export_menu, self.C['panel_light'],
                  self.C['border_glow'], side='right', padx=4)

        # Stats inline
        stats_frame = tk.Frame(parent, bg=self.C['panel'])
        stats_frame.pack(side=tk.RIGHT, padx=20)

        self._stat_labels: Dict[str, tk.Label] = {}
        for key, label, color in [
            ('attempts', 'Attempts', self.C['text_dim']),
            ('dns',      'DNS',      self.C['teal']),
            ('found',    'Found',    self.C['green']),
            ('runtime',  'Time',     self.C['amber']),
        ]:
            sf = tk.Frame(stats_frame, bg=self.C['panel'])
            sf.pack(side=tk.LEFT, padx=10)
            tk.Label(sf, text=label, bg=self.C['panel'], fg=self.C['text_faint'],
                     font=('Segoe UI', 7)).pack()
            lbl = tk.Label(sf, text='0', bg=self.C['panel'], fg=color,
                           font=('Segoe UI', 11, 'bold'))
            lbl.pack()
            self._stat_labels[key] = lbl

    # ── Control Panel ──────────────────────────────────────────────────────────
    def _build_control_panel(self, parent):
        p, c = self._panel(parent, '🎮  Controls')
        p.pack(fill=tk.X, pady=(0, 6))

        # Main action buttons
        self._start_btn  = self._styled_btn(c, '▶  START',   self._start,
                                             '#2E7D32', '#43A047', '#1B5E20')
        self._pause_btn  = self._styled_btn(c, '⏸  PAUSE',   self._pause,
                                             '#E65100', '#FB8C00', '#BF360C',
                                             state=tk.DISABLED)
        self._resume_btn = self._styled_btn(c, '▶  RESUME',  self._resume,
                                             '#1565C0', '#1976D2', '#0D47A1',
                                             state=tk.DISABLED)
        self._stop_btn   = self._styled_btn(c, '⏹  STOP',    self._stop,
                                             '#B71C1C', '#D32F2F', '#7F0000',
                                             state=tk.DISABLED)

        self._divider(c)

        # Target sites
        self._label(c, '🎯 Target Sites')
        self._target_spin = tk.Spinbox(c, from_=1, to=200,
                                       textvariable=self.target_var,
                                       width=8, justify='center',
                                       bg=self.C['panel_light'], fg=self.C['accent'],
                                       buttonbackground=self.C['border'],
                                       font=('Segoe UI', 11, 'bold'),
                                       relief=tk.FLAT, disabledbackground=self.C['panel'])
        self._target_spin.pack(pady=(0, 8))

        self._divider(c)

        # Workers
        self._label(c, f'⚙  Workers: {self.workers_var.get()}')
        self._workers_lbl = c.winfo_children()[-1]
        workers_scale = tk.Scale(c, from_=1, to=25, orient=tk.HORIZONTAL,
                                 variable=self.workers_var,
                                 bg=self.C['panel'], fg=self.C['text'],
                                 highlightthickness=0, troughcolor=self.C['border'],
                                 activebackground=self.C['accent'],
                                 sliderrelief=tk.FLAT, length=180, showvalue=False,
                                 command=lambda v: self._workers_lbl.config(
                                     text=f'⚙  Workers: {int(float(v))}'))
        workers_scale.pack(fill=tk.X)

        # Batch size
        self._label(c, f'📦 Batch Size: {self.batch_var.get()}')
        self._batch_lbl = c.winfo_children()[-1]
        batch_scale = tk.Scale(c, from_=5, to=60, orient=tk.HORIZONTAL,
                               variable=self.batch_var,
                               bg=self.C['panel'], fg=self.C['text'],
                               highlightthickness=0, troughcolor=self.C['border'],
                               activebackground=self.C['teal'],
                               sliderrelief=tk.FLAT, length=180, showvalue=False,
                               command=lambda v: self._batch_lbl.config(
                                   text=f'📦 Batch Size: {int(float(v))}'))
        batch_scale.pack(fill=tk.X)

        self._divider(c)

        # Speed preset
        self._label(c, '⚡ Speed Preset')
        speed_combo = ttk.Combobox(c, textvariable=self.speed_var,
                                   values=['0.01', '0.05', '0.1', '0.2', '0.5'],
                                   state='readonly', width=10,
                                   font=('Segoe UI', 9))
        speed_combo.pack(pady=(0, 8))

        # Search mode
        self._label(c, '🔍 Search Mode')
        mode_combo = ttk.Combobox(c, textvariable=self.mode_var,
                                  values=['Adaptive', 'Aggressive', 'Focused',
                                          'Markov-Only', 'Seeded'],
                                  state='readonly', width=14,
                                  font=('Segoe UI', 9))
        mode_combo.pack(pady=(0, 8))

        # Seed keywords
        self._label(c, '🌱 Seed Keywords (comma-sep)')
        seed_entry = tk.Entry(c, textvariable=self.seed_var,
                              bg=self.C['panel_light'], fg=self.C['text'],
                              insertbackground=self.C['text'],
                              font=('Segoe UI', 9), relief=tk.FLAT)
        seed_entry.pack(fill=tk.X, pady=(0, 4))

        self._divider(c)

        # WHOIS toggle
        self._check(c, '  Fetch WHOIS Dates', self.whois_var)
        self._check(c, '  ML Optimization',   self.ml_enabled_var,
                    command=self._toggle_ml)

        self._divider(c)

        # Train ML button
        self._btn(c, '🧠 Train ML Model', self._train_ml,
                  self.C['accent_dim'], self.C['accent'])

        # ML status
        self._ml_status_lbl = tk.Label(c, text='ML: Not trained',
                                        bg=self.C['panel'], fg=self.C['text_faint'],
                                        font=('Segoe UI', 7))
        self._ml_status_lbl.pack(pady=(2, 0))

    # ── Filter Panel ───────────────────────────────────────────────────────────
    def _build_filter_panel(self, parent):
        p, c = self._panel(parent, '🔧  Filters')
        p.pack(fill=tk.X, pady=(0, 6))

        self._check(c, '  Enable Filters', self.filter_var,
                    command=lambda: setattr(self.explorer.filter_rules,
                                            'use_custom_rules', self.filter_var.get()))

        self._divider(c)
        self._label(c, '🌐 TLDs')
        tld_grid = tk.Frame(c, bg=self.C['panel'])
        tld_grid.pack(fill=tk.X)
        display_tlds = ['.com', '.net', '.org', '.io', '.co', '.app', '.xyz', '.dev']
        for i, tld in enumerate(display_tlds):
            var = tk.BooleanVar(value=True)
            cb = tk.Checkbutton(tld_grid, text=tld, variable=var,
                                bg=self.C['panel'], fg=self.C['text_dim'],
                                selectcolor=self.C['panel_light'],
                                activebackground=self.C['panel'],
                                font=('Segoe UI', 8),
                                command=self._update_tld_filters)
            cb.grid(row=i // 2, column=i % 2, sticky='w', padx=2, pady=1)
            self.tld_vars[tld] = var

        self._divider(c)
        self._label(c, '🚫 Blocked Keywords')
        self._blocked_text = tk.Text(c, height=3, bg=self.C['panel_light'],
                                      fg=self.C['text_dim'],
                                      insertbackground=self.C['text'],
                                      font=('Segoe UI', 8), relief=tk.FLAT,
                                      wrap=tk.WORD)
        self._blocked_text.pack(fill=tk.X, pady=(0, 4))
        self._blocked_text.insert('1.0', 'adult\ncasino\ngambling')
        self._btn(c, '✓ Apply Keywords', self._apply_keywords,
                  self.C['accent_dim'], self.C['accent'], pady=4)

        self._divider(c)
        # Length controls
        for label, var_name, default in [('Min Length', '_min_len', 3),
                                          ('Max Length', '_max_len', 22)]:
            setattr(self, var_name, tk.IntVar(value=default))
            row = tk.Frame(c, bg=self.C['panel'])
            row.pack(fill=tk.X, pady=1)
            tk.Label(row, text=label, bg=self.C['panel'], fg=self.C['text_dim'],
                     font=('Segoe UI', 8), width=10, anchor='w').pack(side=tk.LEFT)
            tk.Spinbox(row, from_=1, to=40, textvariable=getattr(self, var_name),
                       width=4, font=('Segoe UI', 8),
                       bg=self.C['panel_light'], fg=self.C['accent'],
                       buttonbackground=self.C['border'], relief=tk.FLAT,
                       command=self._update_length_filter).pack(side=tk.LEFT, padx=4)

    # ── Preview Panel ──────────────────────────────────────────────────────────
    def _build_preview_panel(self, parent):
        p, c = self._panel(parent, '🔮  Live Preview')
        p.pack(fill=tk.X, pady=(0, 6))

        inner = tk.Frame(c, bg='#0D131F', highlightbackground=self.C['border'],
                         highlightthickness=1)
        inner.pack(fill=tk.X, padx=2, pady=2)

        self._prev_pattern = tk.Label(inner, text='Ready...',
                                       bg='#0D131F', fg=self.C['text_faint'],
                                       font=('Segoe UI', 8))
        self._prev_pattern.pack(pady=(8, 2))

        self._prev_domain = tk.Label(inner, text='waiting to start...',
                                      bg='#0D131F', fg=self.C['accent'],
                                      font=('Consolas', 15, 'bold'))
        self._prev_domain.pack(pady=4)

        self._prev_info = tk.Label(inner, text='',
                                    bg='#0D131F', fg=self.C['text_dim'],
                                    font=('Segoe UI', 8))
        self._prev_info.pack(pady=(2, 8))

    # ── Patterns Panel ─────────────────────────────────────────────────────────
    def _build_patterns_panel(self, parent):
        p, c = self._panel(parent, '🎲  Generation Patterns')
        p.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(c, bg=self.C['panel'], highlightthickness=0)
        sb     = ttk.Scrollbar(c, orient='vertical', command=canvas.yview,
                                style='V.TScrollbar')
        self._pat_frame = tk.Frame(canvas, bg=self.C['panel'])
        self._pat_frame.bind('<Configure>',
                              lambda e: canvas.configure(
                                  scrollregion=canvas.bbox('all')))
        canvas.create_window((0, 0), window=self._pat_frame, anchor='nw')
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self._mousewheel(canvas)

        self._pat_bars:   Dict[str, tk.Frame]  = {}
        self._pat_labels: Dict[str, tk.Label]  = {}
        self._pat_hit_labels: Dict[str, tk.Label] = {}

        for pat in self.explorer.patterns:
            name  = pat['name'].replace('_', ' ').title()
            row   = tk.Frame(self._pat_frame, bg=self.C['panel'])
            row.pack(fill=tk.X, padx=4, pady=2)

            # Name
            tk.Label(row, text=name, bg=self.C['panel'], fg=self.C['text_dim'],
                     font=('Segoe UI', 8), width=18, anchor='w').pack(side=tk.LEFT)

            # Bar bg
            bar_bg = tk.Frame(row, bg=self.C['border'], height=12, width=80)
            bar_bg.pack(side=tk.LEFT, padx=4)
            bar_bg.pack_propagate(False)
            bar_fill = tk.Frame(bar_bg, bg=self.C['accent'], height=12)
            bar_fill.place(x=0, y=0, relwidth=pat['weight'] * 2, relheight=1)
            self._pat_bars[pat['name']] = bar_fill

            # Pct
            pct_lbl = tk.Label(row, text=f"{pat['weight']*100:.0f}%",
                                bg=self.C['panel'], fg=self.C['accent'],
                                font=('Segoe UI', 7, 'bold'), width=4)
            pct_lbl.pack(side=tk.LEFT)
            self._pat_labels[pat['name']] = pct_lbl

            # Hits
            hit_lbl = tk.Label(row, text='0', bg=self.C['panel'],
                                fg=self.C['green'], font=('Segoe UI', 7), width=3)
            hit_lbl.pack(side=tk.LEFT, padx=2)
            self._pat_hit_labels[pat['name']] = hit_lbl

    # ── Activity Log ───────────────────────────────────────────────────────────
    def _build_activity_panel(self, parent):
        p, c = self._panel(parent, '📡  Live Activity')
        p.pack(fill=tk.BOTH, expand=True, pady=(0, 4))

        self._activity_text = tk.Text(
            c, bg=self.C['panel'], fg=self.C['text_faint'],
            font=('Consolas', 7), relief=tk.FLAT, wrap=tk.NONE, state=tk.DISABLED)
        sb = ttk.Scrollbar(c, orient='vertical',
                            command=self._activity_text.yview, style='V.TScrollbar')
        self._activity_text.configure(yscrollcommand=sb.set)
        self._activity_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self._activity_text.tag_config('fail',    foreground='#FF4444')
        self._activity_text.tag_config('success', foreground='#55EE77')
        self._activity_text.tag_config('dns',     foreground=self.C['amber'])
        self._mousewheel(self._activity_text)

    # ── Dork Panel ─────────────────────────────────────────────────────────────
    def _build_dork_panel(self, parent):
        p, c = self._panel(parent, '🔎  Google Dorks')
        p.pack(fill=tk.BOTH, expand=True)

        self._dork_hint = tk.Label(c, text='Click  🔎 Dork  on any card to start.',
                                    bg=self.C['panel'], fg=self.C['text_faint'],
                                    font=('Segoe UI', 8), anchor='w')
        self._dork_hint.pack(fill=tk.X, pady=(0, 4))

        canvas = tk.Canvas(c, bg=self.C['panel'], highlightthickness=0)
        sb = ttk.Scrollbar(c, orient='vertical', command=canvas.yview,
                            style='V.TScrollbar')
        self._dork_frame = tk.Frame(canvas, bg=self.C['panel'])
        self._dork_frame.bind('<Configure>',
                               lambda e: canvas.configure(
                                   scrollregion=canvas.bbox('all')))
        canvas.create_window((0, 0), window=self._dork_frame, anchor='nw')
        canvas.configure(yscrollcommand=sb.set)

        def _resize_dork(e):
            try:
                canvas.itemconfig(canvas.find_all()[0], width=e.width)
            except Exception:
                pass
        canvas.bind('<Configure>', _resize_dork)

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self._dork_canvas = canvas
        self._mousewheel(canvas)

    def _dork_site(self, domain: str):
        """Add or reveal a collapsible dork section for the given domain."""
        if hasattr(self, '_dork_hint') and self._dork_hint.winfo_exists():
            self._dork_hint.config(text='')

        if domain in self._dork_sections:
            sec = self._dork_sections[domain]
            if sec['collapsed']:
                self._toggle_dork_section(domain)
            self._dork_canvas.update_idletasks()
            self._dork_canvas.yview_moveto(1.0)
            return

        # ── Build new section ────────────────────────────────────────────────
        sec_outer = tk.Frame(self._dork_frame, bg=self.C['border'], padx=1, pady=1)
        sec_outer.pack(fill=tk.X, padx=4, pady=3)

        # Header bar
        hdr = tk.Frame(sec_outer, bg='#1C2E50', cursor='hand2', height=28)
        hdr.pack(fill=tk.X)
        hdr.pack_propagate(False)

        toggle_lbl = tk.Label(hdr, text='▼', bg='#1C2E50', fg=self.C['accent'],
                               font=('Segoe UI', 9, 'bold'), width=2)
        toggle_lbl.pack(side=tk.LEFT, padx=(6, 2))

        tk.Label(hdr, text=domain, bg='#1C2E50', fg=self.C['teal'],
                 font=('Consolas', 9, 'bold')).pack(side=tk.LEFT, padx=(0, 6))

        tk.Label(hdr, text=f'{len(DORK_QUERIES)} queries', bg='#1C2E50',
                 fg=self.C['text_faint'], font=('Segoe UI', 7)).pack(side=tk.LEFT)

        open_all_btn = tk.Button(
            hdr, text='🌍 Open All', bg='#1C2E50', fg=self.C['amber'],
            font=('Segoe UI', 7, 'bold'), relief=tk.FLAT, cursor='hand2',
            padx=6, pady=0, activebackground=self.C['border'],
            activeforeground=self.C['amber'],
            command=lambda d=domain: self._open_all_dorks(d))
        open_all_btn.pack(side=tk.RIGHT, padx=6)
        open_all_btn.bind('<Enter>',
                           lambda e: open_all_btn.config(bg=self.C['border']))
        open_all_btn.bind('<Leave>',
                           lambda e: open_all_btn.config(bg='#1C2E50'))

        # Body — one row per dork query
        body = tk.Frame(sec_outer, bg=self.C['panel'])
        body.pack(fill=tk.X)

        for qlabel, query_tmpl in DORK_QUERIES:
            query = query_tmpl.replace('{d}', domain)
            url   = 'https://www.google.com/search?q=' + urllib.parse.quote(query)

            row = tk.Frame(body, bg=self.C['panel'],
                           highlightbackground=self.C['border'], highlightthickness=0)
            row.pack(fill=tk.X, padx=6, pady=1)

            # Label (left)
            tk.Label(row, text=qlabel, bg=self.C['panel'], fg=self.C['text_dim'],
                     font=('Segoe UI', 8), anchor='w', width=22).pack(side=tk.LEFT)

            # Search button (right)
            btn = tk.Button(row, text='🔍', bg=self.C['accent_dim'], fg='white',
                             font=('Segoe UI', 7), relief=tk.FLAT, cursor='hand2',
                             padx=5, pady=0, activebackground=self.C['accent'],
                             activeforeground='white',
                             command=lambda u=url: webbrowser.open(u))
            btn.pack(side=tk.RIGHT, padx=(2, 0))
            btn.bind('<Enter>', lambda e, b=btn: b.config(bg=self.C['accent']))
            btn.bind('<Leave>', lambda e, b=btn: b.config(bg=self.C['accent_dim']))

            # Query text (fills remaining space)
            q_lbl = tk.Label(row, text=query, bg=self.C['panel'],
                              fg=self.C['text_faint'], font=('Consolas', 7),
                              anchor='w')
            q_lbl.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 4))

        self._dork_sections[domain] = {
            'collapsed': False,
            'body':       body,
            'toggle_lbl': toggle_lbl,
            'hdr':        hdr,
        }

        for w in (hdr, toggle_lbl):
            w.bind('<Button-1>', lambda e, d=domain: self._toggle_dork_section(d))
        hdr.bind('<Enter>', lambda e: hdr.config(bg='#263B60'))
        hdr.bind('<Leave>', lambda e: hdr.config(bg='#1C2E50'))

        self._dork_canvas.update_idletasks()
        self._dork_canvas.yview_moveto(1.0)

    def _toggle_dork_section(self, domain: str):
        sec = self._dork_sections.get(domain)
        if not sec:
            return
        if sec['collapsed']:
            sec['body'].pack(fill=tk.X)
            sec['toggle_lbl'].config(text='▼')
            sec['collapsed'] = False
        else:
            sec['body'].pack_forget()
            sec['toggle_lbl'].config(text='▶')
            sec['collapsed'] = True
        try:
            self._dork_canvas.configure(
                scrollregion=self._dork_canvas.bbox('all'))
        except Exception:
            pass

    def _open_all_dorks(self, domain: str):
        if not messagebox.askyesno(
                'Open All Dorks',
                f'Open all {len(DORK_QUERIES)} dork searches for {domain}?\n'
                f'This opens {len(DORK_QUERIES)} browser tabs.'):
            return
        def _open():
            for _, query_tmpl in DORK_QUERIES:
                query = query_tmpl.replace('{d}', domain)
                url   = 'https://www.google.com/search?q=' + urllib.parse.quote(query)
                webbrowser.open(url)
                time.sleep(0.6)
        threading.Thread(target=_open, daemon=True).start()

    # ── Discoveries Panel ──────────────────────────────────────────────────────
    def _clear_discoveries(self):
        """Clear all discovery cards from the panel."""
        for w in self._disc_frame.winfo_children():
            w.destroy()
        self._disc_welcome = tk.Label(self._disc_frame,
                                       text='Cleared. Start a new search!',
                                       bg=self.C['panel'], fg=self.C['text_faint'],
                                       font=('Segoe UI', 9))
        self._disc_welcome.pack(pady=20)

    def _build_discoveries_panel(self, parent):
        p, c = self._panel(parent, '✨  Discoveries')
        p.pack(fill=tk.BOTH, expand=True, pady=(0, 6))

        # Toolbar row above the scrollable list
        toolbar = tk.Frame(c, bg=self.C['panel'])
        toolbar.pack(fill=tk.X, pady=(0, 4))
        self._small_btn(toolbar, '🗑 Clear',  self._clear_discoveries,
                         self.C['badge_error'],  self.C['red'])
        self._small_btn(toolbar, '💾 Export ▾', self._show_export_menu,
                         self.C['panel_light'], self.C['accent'])
        self._small_btn(toolbar, '🌍 Open All', self._batch_open_all,
                         '#1A2A40', self.C['teal'])

        canvas = tk.Canvas(c, bg=self.C['panel'], highlightthickness=0)
        sb     = ttk.Scrollbar(c, orient='vertical', command=canvas.yview,
                                style='V.TScrollbar')
        self._disc_frame = tk.Frame(canvas, bg=self.C['panel'])
        self._disc_frame.bind('<Configure>',
                               lambda e: canvas.configure(
                                   scrollregion=canvas.bbox('all')))
        canvas.create_window((0, 0), window=self._disc_frame, anchor='nw')
        canvas.configure(yscrollcommand=sb.set)

        def _resize(e):
            try:
                canvas.itemconfig(canvas.find_all()[0], width=e.width)
            except Exception:
                pass
        canvas.bind('<Configure>', _resize)

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self._disc_canvas = canvas
        self._mousewheel(canvas)

        self._disc_welcome = tk.Label(self._disc_frame,
                                       text='Waiting for discoveries...',
                                       bg=self.C['panel'], fg=self.C['text_faint'],
                                       font=('Segoe UI', 9))
        self._disc_welcome.pack(pady=20)

    # ── Saves Panel ────────────────────────────────────────────────────────────
    def _build_saves_panel(self, parent):
        p, c = self._panel(parent, '⭐  Saved Sites')
        p.pack(fill=tk.X)

        canvas = tk.Canvas(c, bg=self.C['panel'], highlightthickness=0, height=160)
        sb     = ttk.Scrollbar(c, orient='vertical', command=canvas.yview,
                                style='V.TScrollbar')
        self._saves_frame = tk.Frame(canvas, bg=self.C['panel'])
        self._saves_frame.bind('<Configure>',
                                lambda e: canvas.configure(
                                    scrollregion=canvas.bbox('all')))
        canvas.create_window((0, 0), window=self._saves_frame, anchor='nw')
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self._mousewheel(canvas)
        self._saves_canvas = canvas

        self._saves_empty = tk.Label(self._saves_frame,
                                      text='No saves yet — click ⭐ on a discovery',
                                      bg=self.C['panel'], fg=self.C['text_faint'],
                                      font=('Segoe UI', 8), wraplength=260)
        self._saves_empty.pack(pady=10)

    # ── Discovery Card ─────────────────────────────────────────────────────────
    def _add_discovery_card(self, data: dict):
        # Remove welcome label on first card
        if hasattr(self, '_disc_welcome') and self._disc_welcome.winfo_exists():
            self._disc_welcome.destroy()

        domain    = data['domain']
        site_type = data.get('type', 'unknown')
        pattern   = data.get('pattern', '').replace('_', ' ').title()
        ts        = datetime.now().strftime('%H:%M:%S')

        # Type badge colors
        type_cfg  = {
            'active':         (self.C['badge_active'], self.C['green'],  '✅ Active'),
            'parked/for-sale':(self.C['badge_parked'], self.C['amber'],  '🏷 Parked/Sale'),
            'restricted':     (self.C['badge_rest'],   self.C['teal'],   '🔒 Restricted'),
            '404-page':       (self.C['badge_error'],  self.C['red'],    '404 Not Found'),
        }
        badge_bg, badge_fg, badge_txt = type_cfg.get(
            site_type, (self.C['panel_light'], self.C['text_dim'], f'❓ {site_type}'))

        # ── Card outer
        card_outer = tk.Frame(self._disc_frame, bg=self.C['border'], pady=1, padx=1)
        card_outer.pack(fill=tk.X, padx=6, pady=4)

        card = tk.Frame(card_outer, bg=self.C['panel_light'])
        card.pack(fill=tk.X)

        inner = tk.Frame(card, bg=self.C['panel_light'])
        inner.pack(fill=tk.X, padx=10, pady=8)

        # ── Header row
        hdr = tk.Frame(inner, bg=self.C['panel_light'])
        hdr.pack(fill=tk.X)

        num_badge = tk.Frame(hdr, bg=self.C['accent_dim'], width=30, height=22)
        num_badge.pack_propagate(False)
        num_badge.pack(side=tk.LEFT, padx=(0, 6))
        tk.Label(num_badge, text=str(self.explorer.http_successes),
                 bg=self.C['accent_dim'], fg='white',
                 font=('Segoe UI', 9, 'bold')).pack(expand=True)

        # Type badge packed RIGHT first so domain label fills remaining space
        tbadge = tk.Frame(hdr, bg=badge_bg, padx=5, pady=2)
        tbadge.pack(side=tk.RIGHT, padx=(4, 0))
        tk.Label(tbadge, text=badge_txt, bg=badge_bg, fg=badge_fg,
                 font=('Segoe UI', 7, 'bold')).pack()

        domain_lbl = tk.Label(hdr, text=f'https://{domain}',
                 bg=self.C['panel_light'], fg=self.C['teal'],
                 font=('Consolas', 10, 'bold'), cursor='hand2',
                 anchor='w', wraplength=1)
        domain_lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)
        domain_lbl.bind('<Button-1>', lambda e, d=domain: webbrowser.open(f'https://{d}'))
        # Dynamic wraplength so domain never overflows the card
        def _set_domain_wrap(e, lbl=domain_lbl):
            w = e.width - 10
            if w > 40:
                lbl.config(wraplength=w)
        hdr.bind('<Configure>', _set_domain_wrap)

        # ── Info row
        info_row = tk.Frame(inner, bg=self.C['panel_light'])
        info_row.pack(fill=tk.X, pady=(4, 0))
        tk.Label(info_row, text=f'Pattern: {pattern}  •  {ts}',
                 bg=self.C['panel_light'], fg=self.C['text_faint'],
                 font=('Segoe UI', 7), anchor='w', wraplength=500).pack(
                 fill=tk.X, expand=True)

        # ── Date row (initially empty, filled after WHOIS)
        date_lbl = tk.Label(inner, text='📅 Fetching dates...' if self.whois_var.get()
                            else '', bg=self.C['panel_light'],
                            fg=self.C['text_faint'], font=('Segoe UI', 7),
                            anchor='w', justify='left', wraplength=500)
        date_lbl.pack(fill=tk.X, pady=(3, 0))
        def _set_date_wrap(e, lbl=date_lbl):
            w = e.width - 10
            if w > 40:
                lbl.config(wraplength=w)
        date_lbl.bind('<Configure>', _set_date_wrap)

        # HTTP date if available
        http_lm = data.get('http_last_mod', '')
        http_sv  = data.get('http_server', '')
        if http_lm:
            parts_http = [f'📅 Last-Modified: {http_lm}']
            if http_sv:
                parts_http.append(f'🖥 Server: {http_sv}')
            date_lbl.config(text='  •  '.join(parts_http))

        # ── Screenshot thumbnail area
        thumb_outer = tk.Frame(inner, bg=self.C['border'], height=162, padx=1, pady=1)
        thumb_outer.pack(fill=tk.X, pady=(6, 0))
        thumb_outer.pack_propagate(False)
        thumb_inner = tk.Frame(thumb_outer, bg='#0A0F1A')
        thumb_inner.pack(fill=tk.BOTH, expand=True)
        thumb_inner.pack_propagate(False)

        if SELENIUM_AVAILABLE and PIL_AVAILABLE and site_type == 'active':
            placeholder_txt = '📷  Loading preview…'
            placeholder_fg  = self.C['text_faint']
        elif not (SELENIUM_AVAILABLE and PIL_AVAILABLE):
            placeholder_txt = '📷  Install selenium + Pillow for previews'
            placeholder_fg  = self.C['text_faint']
        else:
            placeholder_txt = '📷  No preview for non-active sites'
            placeholder_fg  = self.C['text_faint']

        thumb_lbl = tk.Label(thumb_inner, text=placeholder_txt,
                             bg='#0A0F1A', fg=placeholder_fg,
                             font=('Segoe UI', 8), cursor='hand2',
                             compound='center')
        thumb_lbl.pack(fill=tk.BOTH, expand=True)
        thumb_lbl.bind('<Button-1>', lambda e, d=domain: webbrowser.open(f'https://{d}'))

        # ── Button row
        btn_row = tk.Frame(inner, bg=self.C['panel_light'])
        btn_row.pack(fill=tk.X, pady=(6, 2))

        self._small_btn(btn_row, '🌐 Visit',
                         lambda d=domain: webbrowser.open(f'https://{d}'),
                         self.C['accent_dim'], self.C['accent'])
        self._small_btn(btn_row, '📋 Copy',
                         lambda d=domain: self._copy(f'https://{d}'),
                         '#1A3A3A', self.C['teal'])
        self._small_btn(btn_row, '⭐ Save',
                         lambda d=domain: self._save_site(d),
                         '#3A3010', self.C['amber'])
        self._small_btn(btn_row, '🔎 Dork',
                         lambda d=domain: self._dork_site(d),
                         '#1A1830', self.C['accent_h'])

        # Hover
        def _hover_on(e):
            for w in (card, inner, hdr, info_row, btn_row, date_lbl):
                try:
                    w.config(bg=self.C['panel'])
                except Exception:
                    pass
        def _hover_off(e):
            for w in (card, inner, hdr, info_row, btn_row, date_lbl):
                try:
                    w.config(bg=self.C['panel_light'])
                except Exception:
                    pass
        for w in (card, inner, hdr):
            w.bind('<Enter>', _hover_on)
            w.bind('<Leave>', _hover_off)

        # Scroll to bottom
        self._disc_canvas.update_idletasks()
        self._disc_canvas.yview_moveto(1.0)

        # Async WHOIS fetch
        if self.whois_var.get():
            def _whois_cb(updated: dict):
                created  = updated.get('whois_created',   '')
                updated_ = updated.get('whois_updated',   '')
                expires  = updated.get('whois_expires',   '')
                registrar= updated.get('whois_registrar', '')
                parts = []
                if created:   parts.append(f'📅 Created: {created}')
                if updated_:  parts.append(f'✏ Updated: {updated_}')
                if expires:   parts.append(f'⏳ Expires: {expires}')
                if registrar: parts.append(f'🏢 {registrar[:40]}')
                text = '\n'.join(parts) if parts else '📅 No WHOIS data found'
                self.root.after(0, lambda: date_lbl.config(text=text)
                                if date_lbl.winfo_exists() else None)
            self.explorer.fetch_whois_async(data, _whois_cb)

        # Async screenshot capture (active sites only, selenium+PIL required)
        if SELENIUM_AVAILABLE and PIL_AVAILABLE and site_type == 'active':
            self._take_screenshot(domain, thumb_lbl)

    def _take_screenshot(self, domain: str, lbl: tk.Label):
        """Capture a headless screenshot and update label image in main thread."""
        def _capture():
            photo = ScreenshotCapture.capture(f'https://{domain}')
            def _update():
                if not lbl.winfo_exists():
                    return
                if photo:
                    self._card_screenshots[domain] = photo  # keep reference
                    lbl.config(image=photo, text='', bg='#0A0F1A')
                else:
                    lbl.config(text='📷  Preview unavailable',
                               fg=self.C['text_faint'])
            self.root.after(0, _update)
        threading.Thread(target=_capture, daemon=True).start()


    def _refresh_saves_panel(self):
        for w in self._saves_frame.winfo_children():
            w.destroy()
        if not self.favorites:
            self._saves_empty = tk.Label(self._saves_frame,
                                          text='No saves yet — click ⭐ on a discovery',
                                          bg=self.C['panel'], fg=self.C['text_faint'],
                                          font=('Segoe UI', 8), wraplength=260)
            self._saves_empty.pack(pady=10)
            return
        for domain in self.favorites:
            row = tk.Frame(self._saves_frame, bg=self.C['panel_light'],
                           highlightbackground=self.C['border'], highlightthickness=1)
            row.pack(fill=tk.X, padx=4, pady=2)
            inner = tk.Frame(row, bg=self.C['panel_light'])
            inner.pack(fill=tk.X, padx=6, pady=4)
            tk.Label(inner, text=domain, bg=self.C['panel_light'], fg=self.C['teal'],
                     font=('Segoe UI', 9, 'bold'), cursor='hand2').pack(side=tk.LEFT,
                     fill=tk.X, expand=True)
            inner.winfo_children()[-1].bind('<Button-1>',
                lambda e, d=domain: webbrowser.open(f'https://{d}'))
            btn_f = tk.Frame(inner, bg=self.C['panel_light'])
            btn_f.pack(side=tk.RIGHT)
            for txt, cmd, fg in [
                ('🌐', lambda d=domain: webbrowser.open(f'https://{d}'), self.C['accent']),
                ('📋', lambda d=domain: self._copy(f'https://{d}'), self.C['teal']),
                ('✖',  lambda d=domain: self._remove_save(d), self.C['red']),
            ]:
                b = tk.Button(btn_f, text=txt, command=cmd, bg=self.C['panel_light'],
                              fg=fg, font=('Segoe UI', 9), relief=tk.FLAT,
                              cursor='hand2', activebackground=self.C['panel'],
                              activeforeground=fg, width=2)
                b.pack(side=tk.LEFT, padx=1)

    # ── Actions ────────────────────────────────────────────────────────────────
    def _start(self):
        if self.explorer.running:
            return
        # Re-read config
        self.explorer.target_sites = self.target_var.get()
        self.explorer.num_workers  = self.workers_var.get()
        self.explorer.reset_collection()
        self.explorer.running = True
        self.explorer.paused  = False

        # Apply seed keywords
        raw = self.seed_var.get().strip()
        self.explorer.seed_keywords = [k.strip() for k in raw.split(',') if k.strip()]

        # Apply search mode weights
        self._apply_mode(self.mode_var.get())

        # Clear discoveries
        for w in self._disc_frame.winfo_children():
            w.destroy()
        self._disc_welcome = tk.Label(self._disc_frame,
                                       text='Waiting for discoveries...',
                                       bg=self.C['panel'], fg=self.C['text_faint'],
                                       font=('Segoe UI', 9))
        self._disc_welcome.pack(pady=20)

        # Button states
        self._start_btn.config(state=tk.DISABLED)
        self._pause_btn.config(state=tk.NORMAL)
        self._stop_btn.config(state=tk.NORMAL)
        self._target_spin.config(state=tk.DISABLED)

        self.start_time = time.time()
        self._progress_var.set(0)
        self._set_status('Exploring...')

        # Capture tkinter var values in main thread before handing to worker thread
        self._run_batch_size = self.batch_var.get()
        self._run_speed      = float(self.speed_var.get())

        self.explorer_thread = threading.Thread(
            target=self._run_loop, daemon=True)
        self.explorer_thread.start()

    def _apply_mode(self, mode: str):
        """Adjust pattern weights based on search mode. Always resets to base first."""
        # Reset to original weights to prevent compounding across restarts
        for p in self.explorer.patterns:
            p['weight'] = self.explorer._base_weights[p['name']]

        if mode == 'Aggressive':
            for p in self.explorer.patterns:
                if p['name'] in ('acronym_style', 'vowel_drop', 'startup_name',
                                  'phonetic_hash'):
                    p['weight'] *= 2.5
        elif mode == 'Focused':
            for p in self.explorer.patterns:
                if p['name'] in ('word_number', 'two_words', 'industry_term',
                                  'geographic', 'person_name'):
                    p['weight'] *= 2.5
        elif mode == 'Markov-Only':
            for p in self.explorer.patterns:
                p['weight'] = 0.95 if p['name'] == 'markov_chain' else 0.005
        elif mode == 'Seeded':
            for p in self.explorer.patterns:
                p['weight'] = 0.85 if p['name'] == 'keyword_seeded' else 0.01
        # Renormalise
        total = sum(p['weight'] for p in self.explorer.patterns)
        for p in self.explorer.patterns:
            p['weight'] /= total

    def _pause(self):
        self.explorer.pause()
        self._pause_btn.config(state=tk.DISABLED)
        self._resume_btn.config(state=tk.NORMAL)
        self._set_status('Paused')

    def _resume(self):
        self.explorer.resume()
        self._pause_btn.config(state=tk.NORMAL)
        self._resume_btn.config(state=tk.DISABLED)
        self._set_status('Exploring...')

    def _stop(self):
        self.explorer.stop()
        if self.explorer_thread and self.explorer_thread.is_alive():
            self.explorer_thread.join(timeout=2.0)
        self._reset_btn_states()
        self._set_status('Stopped')

    def _reset_btn_states(self, normal_start=True):
        self._start_btn.config(state=tk.NORMAL if normal_start else tk.DISABLED)
        self._pause_btn.config(state=tk.DISABLED)
        self._resume_btn.config(state=tk.DISABLED)
        self._stop_btn.config(state=tk.DISABLED)
        self._target_spin.config(state=tk.NORMAL)

    def _run_loop(self):
        # Use pre-captured plain Python values (safe to read from background thread)
        batch = self._run_batch_size
        delay = self._run_speed
        while self.explorer.running:
            if not self.explorer.paused:
                try:
                    self.explorer.explore_batch(batch_size=batch)
                except Exception as e:
                    print(f'[Explorer] batch error: {e}')
                time.sleep(delay)
            else:
                time.sleep(0.2)

    # ── Event Handler ──────────────────────────────────────────────────────────
    def _on_event(self, event_type: str, data):
        if event_type == 'attempt':
            self.root.after(0, self._update_preview, data)
        elif event_type == 'activity':
            self.root.after(0, self._log_activity, data)
        elif event_type == 'success':
            self.root.after(0, self._add_discovery_card, data)
        elif event_type == 'target_reached':
            self.root.after(0, self._on_target_reached, data)
        elif event_type == 'stats':
            self.root.after(0, self._update_stats, data)

    def _update_preview(self, data: dict):
        d = data['domain']
        p = data['pattern'].replace('_', ' ').title()
        colors = [self.C['accent'], self.C['teal'], self.C['green'], self.C['amber']]
        color  = colors[data['attempts'] % len(colors)]
        try:
            self._prev_pattern.config(text=f'⚙  Pattern: {p}')
            self._prev_domain.config(text=d, fg=color)
            self._prev_info.config(
                text=f"Batch: {data.get('batch_size', 1)}  •  "
                     f"DNS Cache: {len(_DNS_CACHE)}")
        except Exception:
            pass

    def _log_activity(self, data: dict):
        domain = data['domain']
        found  = data.get('found', False)
        try:
            self._activity_text.config(state=tk.NORMAL)
            if found:
                self._activity_text.insert(tk.END,
                    f"✓ {domain} [{data.get('type', '')}]\n", 'success')
            else:
                self._activity_text.insert(tk.END, f"✗ {domain}\n", 'fail')
            lines = int(self._activity_text.index('end-1c').split('.')[0])
            if lines > 400:
                self._activity_text.delete('1.0', f'{lines - 400}.0')
            self._activity_text.see(tk.END)
            self._activity_text.config(state=tk.DISABLED)
        except Exception:
            pass

    def _update_stats(self, stats: dict):
        try:
            self._stat_labels['attempts'].config(text=f"{stats['attempts']:,}")
            self._stat_labels['dns'].config(text=str(stats['dns_successes']))
            self._stat_labels['found'].config(text=str(stats['http_successes']))

            # Pattern bars
            for p in stats['patterns']:
                n = p['name']
                if n in self._pat_bars:
                    w = min(1.0, p['weight'] * 2)
                    self._pat_bars[n].place_configure(relwidth=w)
                    self._pat_labels[n].config(text=f"{p['weight']*100:.0f}%")
                if n in self._pat_hit_labels:
                    hits = stats['pattern_stats'].get(n, {}).get('successes', 0)
                    self._pat_hit_labels[n].config(text=str(hits))

            # Progress bar
            found  = stats['http_successes']
            target = self.explorer.target_sites
            pct    = min(100, (found / max(1, target)) * 100)
            self._progress_var.set(pct)

            # Rate
            if self.start_time:
                elapsed = time.time() - self.start_time
                if elapsed > 0:
                    rate_d = stats['attempts'] / elapsed
                    rate_s = found / (elapsed / 60) if elapsed >= 5 else 0
                    self._rate_var.set(
                        f'{rate_d:.0f} domains/s  •  {rate_s:.1f} sites/min')
        except Exception:
            pass

    def _on_target_reached(self, sites: list):
        self._reset_btn_states()
        self._set_status(f'Done! Found {len(sites)} site(s).')
        self._progress_var.set(100)
        messagebox.showinfo(
            '🎯 Target Reached',
            f'Discovered {len(sites)} website(s)!\n\n'
            f'Attempts: {self.explorer.attempts:,}\n'
            f'DNS hits: {self.explorer.dns_successes}\n'
            f'Time: {int(time.time() - (self.start_time or time.time()))}s\n\n'
            'Sites are shown in the Discoveries panel.\n'
            'Click ⭐ Save to keep any you like!')

    # ── ML / Training ──────────────────────────────────────────────────────────
    def _train_ml(self):
        if not SKLEARN_AVAILABLE:
            messagebox.showerror('ML Unavailable',
                                  'scikit-learn not installed.\n'
                                  'Run: pip install scikit-learn')
            return
        self._ml_status_lbl.config(text='ML: Training...', fg=self.C['amber'])
        def _bg():
            ok = self.explorer.pattern_learner.train()
            def _ui():
                if ok:
                    n = len(self.explorer.pattern_learner.training_data)
                    self._ml_status_lbl.config(
                        text=f'ML: Trained ({n} samples)', fg=self.C['green'])
                else:
                    self._ml_status_lbl.config(
                        text='ML: Need 10+ discoveries', fg=self.C['red'])
            self.root.after(0, _ui)
        threading.Thread(target=_bg, daemon=True).start()

    def _toggle_ml(self):
        if self.ml_enabled_var.get():
            if not self.explorer.pattern_learner.is_trained:
                messagebox.showwarning('Not Trained',
                                        'Train the ML model first.')
                self.ml_enabled_var.set(False)
                return
            self.explorer.ml_enabled = True
            self._ml_status_lbl.config(text='ML: Active ✅', fg=self.C['green'])
        else:
            self.explorer.ml_enabled = False
            self._ml_status_lbl.config(text='ML: Disabled', fg=self.C['text_faint'])

    def _manual_whois(self, domain: str, label: tk.Label):
        label.config(text='🔄 Fetching WHOIS...', fg=self.C['amber'])
        def _fetch():
            dates = DateDetector.lookup(domain)
            parts = []
            if dates.get('created'):  parts.append(f"📅 Created: {dates['created']}")
            if dates.get('updated'):  parts.append(f"✏ Updated: {dates['updated']}")
            if dates.get('expires'):  parts.append(f"⏳ Expires: {dates['expires']}")
            if dates.get('registrar'):parts.append(f"🏢 {dates['registrar'][:30]}")
            text = '  •  '.join(parts) if parts else '📅 No WHOIS data found'
            self.root.after(0, lambda: label.config(text=text, fg=self.C['text_dim'])
                            if label.winfo_exists() else None)
        threading.Thread(target=_fetch, daemon=True).start()

    # ── Save / Favorites ───────────────────────────────────────────────────────
    def _save_site(self, domain: str):
        if domain not in self.favorites:
            self.favorites.append(domain)
            self._refresh_saves_panel()
            self._save_session()

    def _remove_save(self, domain: str):
        if domain in self.favorites:
            self.favorites.remove(domain)
            self._refresh_saves_panel()
            self._save_session()

    # ── Filters ────────────────────────────────────────────────────────────────
    def _update_tld_filters(self):
        allowed = [t for t, v in self.tld_vars.items() if v.get()]
        self.explorer.filter_rules.allowed_tlds = allowed

    def _update_length_filter(self):
        self.explorer.filter_rules.min_length = self._min_len.get()
        self.explorer.filter_rules.max_length = self._max_len.get()

    def _apply_keywords(self):
        txt = self._blocked_text.get('1.0', tk.END)
        kws = {k.strip().lower() for k in txt.split('\n') if k.strip()}
        self.explorer.filter_rules.blocked_words = kws
        messagebox.showinfo('Keywords Applied', f'{len(kws)} keyword(s) set.')

    # ── Export ─────────────────────────────────────────────────────────────────
    def _export_json(self):
        self._export('json')

    def _export(self, fmt: str = 'json'):
        sites = self.explorer.success_history
        if not sites:
            messagebox.showinfo('Export', 'No discoveries to export yet.')
            return
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        try:
            if fmt == 'json':
                fname = f'discoveries_export_{ts}.json'
                with open(fname, 'w', encoding='utf-8') as f:
                    json.dump(sites, f, indent=2)

            elif fmt == 'html':
                fname = f'discoveries_export_{ts}.html'
                rows = ''
                for i, s in enumerate(sites, 1):
                    domain   = s['domain']
                    stype    = s.get('type', 'unknown')
                    pattern  = s.get('pattern', '').replace('_', ' ').title()
                    created  = s.get('whois_created', '')
                    updated  = s.get('whois_updated', '')
                    expires  = s.get('whois_expires', '')
                    lm       = s.get('http_last_mod', '')
                    server   = s.get('http_server', '')
                    date_row = ' | '.join(filter(None, [
                        f'Created: {created}' if created else '',
                        f'Updated: {updated}' if updated else '',
                        f'Expires: {expires}' if expires else '',
                        f'Last-Mod: {lm}'     if lm      else '',
                        f'Server: {server}'   if server  else '',
                    ]))
                    rows += (
                        f'<tr><td>{i}</td>'
                        f'<td><a href="https://{domain}" target="_blank">https://{domain}</a></td>'
                        f'<td>{stype}</td><td>{pattern}</td>'
                        f'<td>{date_row}</td></tr>\n'
                    )
                html = f'''<!DOCTYPE html>
<html><head><meta charset="utf-8">
<title>Website Explorer Discoveries</title>
<style>
body{{font-family:Segoe UI,sans-serif;background:#1C2333;color:#E4EAF6;padding:20px}}
h1{{color:#4F8EF7}}a{{color:#3FC4D8;text-decoration:none}}
a:hover{{text-decoration:underline}}
table{{width:100%;border-collapse:collapse;margin-top:20px}}
th{{background:#2D364F;padding:10px;text-align:left;color:#4F8EF7}}
td{{padding:8px 10px;border-bottom:1px solid #3A4560;font-size:13px}}
tr:nth-child(even){{background:#242B3D}}
</style></head><body>
<h1>✨ Discovered Websites — {datetime.now():%Y-%m-%d %H:%M}</h1>
<p>{len(sites)} sites found</p>
<table><tr>
<th>#</th><th>URL</th><th>Type</th><th>Pattern</th><th>Dates</th>
</tr>
{rows}</table></body></html>'''
                with open(fname, 'w', encoding='utf-8') as f:
                    f.write(html)

            elif fmt == 'txt':
                fname = f'discoveries_export_{ts}.txt'
                with open(fname, 'w', encoding='utf-8') as f:
                    f.write(f'Website Explorer Discoveries — {datetime.now():%Y-%m-%d %H:%M}\n')
                    f.write('=' * 60 + '\n\n')
                    for i, s in enumerate(sites, 1):
                        f.write(f"{i:3}. https://{s['domain']}\n")
                        f.write(f"     Type: {s.get('type','?')}  Pattern: {s.get('pattern','?')}\n")
                        if s.get('whois_created'):
                            f.write(f"     Created: {s['whois_created']}")
                            if s.get('whois_expires'):
                                f.write(f"  Expires: {s['whois_expires']}")
                            f.write('\n')
                        if s.get('http_last_mod'):
                            f.write(f"     Last-Modified: {s['http_last_mod']}\n")
                        f.write('\n')

            messagebox.showinfo('Exported', f'Saved {len(sites)} sites to\n{fname}')
        except Exception as e:
            messagebox.showerror('Export Error', str(e))

    def _show_export_menu(self):
        """Show a popup menu with export format options."""
        menu = tk.Menu(self.root, tearoff=0,
                       bg=self.C['panel_light'], fg=self.C['text'],
                       activebackground=self.C['accent_dim'],
                       activeforeground='white',
                       font=('Segoe UI', 9))
        menu.add_command(label='📄 Export JSON',
                          command=lambda: self._export('json'))
        menu.add_command(label='🌐 Export HTML',
                          command=lambda: self._export('html'))
        menu.add_command(label='📝 Export TXT',
                          command=lambda: self._export('txt'))
        menu.add_separator()
        menu.add_command(label='🌍 Open All in Browser',
                          command=self._batch_open_all)
        try:
            menu.tk_popup(self.root.winfo_pointerx(),
                          self.root.winfo_pointery())
        finally:
            menu.grab_release()

    def _batch_open_all(self):
        sites = self.explorer.success_history
        if not sites:
            messagebox.showinfo('Open All', 'No discoveries yet.')
            return
        if len(sites) > 10:
            if not messagebox.askyesno('Open All',
                                        f'Open {len(sites)} sites in browser?\n'
                                        'This will open many tabs.'):
                return
        def _open():
            for s in sites:
                webbrowser.open(f"https://{s['domain']}")
                time.sleep(0.8)
        threading.Thread(target=_open, daemon=True).start()

    # ── Session ────────────────────────────────────────────────────────────────
    def _save_session(self):
        try:
            data = {
                'favorites':    self.favorites,
                'target':       self.target_var.get(),
                'speed':        self.speed_var.get(),
                'workers':      self.workers_var.get(),
                'batch':        self.batch_var.get(),
                'whois':        self.whois_var.get(),
                'mode':         self.mode_var.get(),
                'seeds':        self.seed_var.get(),
                'discoveries':  self.explorer.success_history[-200:],
            }
            with open('session.json', 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

    def _load_session(self):
        try:
            with open('session.json', 'r', encoding='utf-8') as f:
                d = json.load(f)
            self.favorites = d.get('favorites', [])
            self.target_var.set(d.get('target', 5))
            self.speed_var.set(d.get('speed', '0.05'))
            self.workers_var.set(d.get('workers', 12))
            self.batch_var.set(d.get('batch', 20))
            self.whois_var.set(d.get('whois', True))
            self.mode_var.set(d.get('mode', 'Adaptive'))
            self.seed_var.set(d.get('seeds', ''))
            self.explorer.success_history = d.get('discoveries', [])
            if self.favorites:
                self._refresh_saves_panel()
            if self.explorer.success_history:
                domains = [s['domain'] for s in self.explorer.success_history]
                self.explorer.markov.train(domains)
        except Exception:
            pass

    def _setup_autosave(self):
        def _do():
            self._save_session()
            self.root.after(300_000, _do)
        self.root.after(300_000, _do)

    def _setup_shortcuts(self):
        self.root.bind('<F5>',      lambda e: self._start())
        self.root.bind('<space>',   lambda e: self._pause() if self.explorer.running
                                    and not self.explorer.paused else self._resume())
        self.root.bind('<Control-q>', lambda e: self._quit())
        self.root.bind('<Control-s>', lambda e: self._save_session())

    # ── Periodic Updates ───────────────────────────────────────────────────────
    def _start_periodic_updates(self):
        self._setup_autosave()
        self._tick_display()

    def _tick_display(self):
        # Runtime label
        if self.start_time and self.explorer.running:
            elapsed = int(time.time() - self.start_time)
            m, s    = divmod(elapsed, 60)
            h, m    = divmod(m, 60)
            ts      = f'{h}h {m}m {s}s' if h else (f'{m}m {s}s' if m else f'{s}s')
            self._stat_labels['runtime'].config(text=ts)
        self.root.after(1000, self._tick_display)

    # ── Help ───────────────────────────────────────────────────────────────────
    def _show_help(self):
        win = tk.Toplevel(self.root)
        win.title('Help — Website Explorer Pro v2.0')
        win.geometry('560x640')
        win.configure(bg=self.C['bg'])
        win.transient(self.root)
        win.resizable(False, False)

        hdr = tk.Frame(win, bg=self.C['accent_dim'], height=55)
        hdr.pack(fill=tk.X)
        hdr.pack_propagate(False)
        tk.Label(hdr, text='⌨  Keyboard Shortcuts & Features',
                 bg=self.C['accent_dim'], fg='white',
                 font=('Segoe UI', 13, 'bold')).pack(pady=12)

        body = tk.Frame(win, bg=self.C['panel'])
        body.pack(fill=tk.BOTH, expand=True, padx=16, pady=12)

        hotkeys = [
            ('F5',       'Start exploration'),
            ('Space',    'Pause / Resume'),
            ('F11',      'Toggle fullscreen'),
            ('Esc',      'Exit fullscreen'),
            ('Ctrl+S',   'Save session'),
            ('Ctrl+Q',   'Quit application'),
        ]
        tk.Label(body, text='Keyboard Shortcuts', bg=self.C['panel'],
                 fg=self.C['text'], font=('Segoe UI', 11, 'bold')).pack(
                 anchor='w', pady=(0, 8))
        for key, desc in hotkeys:
            row = tk.Frame(body, bg=self.C['panel'])
            row.pack(fill=tk.X, pady=2)
            tk.Label(row, text=key, bg=self.C['panel_light'], fg=self.C['accent'],
                     font=('Segoe UI', 9, 'bold'), width=14, anchor='w',
                     padx=8, pady=3).pack(side=tk.LEFT)
            tk.Label(row, text=desc, bg=self.C['panel'], fg=self.C['text_dim'],
                     font=('Segoe UI', 9)).pack(side=tk.LEFT, padx=10)

        tk.Frame(body, bg=self.C['border'], height=1).pack(fill=tk.X, pady=10)

        feats = [
            '22 generation strategies including Markov chain, geographic, person names',
            'Parallel batch scanning with up to 25 configurable workers',
            'WHOIS date detection (creation, updated, expiry) via RDAP fallback',
            'HTTP Last-Modified header extraction per discovery',
            'ML pattern learning with scikit-learn (optional)',
            'Adaptive weight system — boosts patterns that find real sites',
            'Seed keywords mode — focus on your own terms',
            '5 search modes: Adaptive / Aggressive / Focused / Markov / Seeded',
            'DNS cache with 45-minute TTL across 200-worker connection pool',
            'WHOIS manual fetch button per discovery card',
            'Auto-saves session every 5 minutes',
            'JSON export with full metadata',
        ]
        tk.Label(body, text='Features', bg=self.C['panel'], fg=self.C['text'],
                 font=('Segoe UI', 11, 'bold')).pack(anchor='w', pady=(0, 6))
        for feat in feats:
            tk.Label(body, text=f'  • {feat}', bg=self.C['panel'],
                     fg=self.C['text_dim'], font=('Segoe UI', 8),
                     anchor='w', wraplength=510, justify='left').pack(
                     anchor='w', pady=1)

        self._btn(body, '✔ Got it', win.destroy, self.C['green'], self.C['green_h'])

    # ── Utility UI Helpers ────────────────────────────────────────────────────
    def _panel(self, parent, title: str) -> Tuple[tk.Frame, tk.Frame]:
        """Create a titled dark panel, return (outer_frame, content_frame)."""
        outer = tk.Frame(parent, bg=self.C['border'], padx=1, pady=1)

        hdr = tk.Frame(outer, bg=self.C['accent_dim'], height=28)
        hdr.pack(fill=tk.X)
        hdr.pack_propagate(False)
        tk.Label(hdr, text=title, bg=self.C['accent_dim'], fg='white',
                 font=('Segoe UI', 9, 'bold')).pack(side=tk.LEFT, padx=10, pady=4)

        content = tk.Frame(outer, bg=self.C['panel'])
        content.pack(fill=tk.BOTH, expand=True, padx=8, pady=6)
        return outer, content

    def _styled_btn(self, parent, text: str, cmd, bg: str, hover: str,
                     press: str = None, state=tk.NORMAL) -> tk.Button:
        press = press or bg
        btn = tk.Button(parent, text=text, command=cmd, bg=bg, fg='white',
                        font=('Segoe UI', 9, 'bold'), relief=tk.FLAT,
                        cursor='hand2', activebackground=hover,
                        activeforeground='white', state=state,
                        padx=12, pady=8, anchor='w',
                        disabledforeground='#555')
        btn.pack(fill=tk.X, pady=2)

        def _enter(e):
            if str(btn['state']) != 'disabled':
                btn.config(bg=hover)
        def _leave(e):
            if str(btn['state']) != 'disabled':
                btn.config(bg=bg)
        def _press(e):
            if str(btn['state']) != 'disabled':
                btn.config(bg=press, relief=tk.SUNKEN)
        def _rel(e):
            if str(btn['state']) != 'disabled':
                btn.config(bg=hover, relief=tk.FLAT)
        btn.bind('<Enter>',          _enter)
        btn.bind('<Leave>',          _leave)
        btn.bind('<Button-1>',       _press)
        btn.bind('<ButtonRelease-1>',_rel)
        return btn

    def _btn(self, parent, text: str, cmd, bg: str, hover: str,
              side='top', padx=4, pady=4) -> tk.Button:
        btn = tk.Button(parent, text=text, command=cmd, bg=bg, fg=self.C['text'],
                        font=('Segoe UI', 8), relief=tk.FLAT, cursor='hand2',
                        activebackground=hover, activeforeground=self.C['text'],
                        padx=10, pady=pady)
        if side == 'right':
            btn.pack(side=tk.RIGHT, padx=padx)
        elif side == 'left':
            btn.pack(side=tk.LEFT, padx=padx)
        else:
            btn.pack(fill=tk.X, pady=2, padx=0)
        btn.bind('<Enter>', lambda e: btn.config(bg=hover))
        btn.bind('<Leave>', lambda e: btn.config(bg=bg))
        return btn

    def _small_btn(self, parent, text: str, cmd, bg: str, fg: str) -> tk.Button:
        btn = tk.Button(parent, text=text, command=cmd, bg=bg, fg=fg,
                        font=('Segoe UI', 7, 'bold'), relief=tk.FLAT,
                        cursor='hand2', activebackground=self.C['border'],
                        activeforeground=fg, padx=8, pady=2)
        btn.pack(side=tk.LEFT, padx=(0, 4))
        btn.bind('<Enter>', lambda e: btn.config(bg=self.C['border']))
        btn.bind('<Leave>', lambda e: btn.config(bg=bg))
        return btn

    def _label(self, parent, text: str) -> tk.Label:
        lbl = tk.Label(parent, text=text, bg=self.C['panel'],
                       fg=self.C['text_dim'], font=('Segoe UI', 8, 'bold'))
        lbl.pack(anchor='w', pady=(6, 2))
        return lbl

    def _divider(self, parent):
        tk.Frame(parent, bg=self.C['border'], height=1).pack(fill=tk.X, pady=4)

    def _check(self, parent, text: str, var: tk.BooleanVar,
                command=None) -> tk.Checkbutton:
        cb = tk.Checkbutton(parent, text=text, variable=var,
                             bg=self.C['panel'], fg=self.C['text_dim'],
                             selectcolor=self.C['panel_light'],
                             activebackground=self.C['panel'],
                             activeforeground=self.C['text'],
                             font=('Segoe UI', 8), command=command)
        cb.pack(anchor='w', pady=1)
        return cb

    def _mousewheel(self, widget):
        def _scroll(event):
            widget.yview_scroll(int(-1 * (event.delta / 120)), 'units')
        def _bind(e):
            widget.bind_all('<MouseWheel>', _scroll)
        def _unbind(e):
            widget.unbind_all('<MouseWheel>')
        widget.bind('<Enter>', _bind)
        widget.bind('<Leave>', _unbind)

    def _copy(self, text: str):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()

    def _set_status(self, msg: str):
        self._statusbar_var.set(f'  {msg}')

    def _quit(self):
        self._save_session()
        self.explorer.cleanup()
        ScreenshotCapture.cleanup()
        self.root.quit()


# ── Entry Point ───────────────────────────────────────────────────────────────
def main():
    root = tk.Tk()
    app  = ExplorerGUI(root)
    root.protocol('WM_DELETE_WINDOW', app._quit)
    root.mainloop()


if __name__ == '__main__':
    main()
