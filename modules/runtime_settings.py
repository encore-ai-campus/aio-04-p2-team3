"""Shared server configuration. Environment variables always take precedence."""
from pathlib import Path
import os

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]


def load_settings():
    # Root is canonical; existing module settings remain compatible.
    for path in (ROOT / '.env', ROOT / 'modules/.env',
                 ROOT / 'modules/3_analytics/.env', ROOT / 'modules/2_data_search/.env'):
        load_dotenv(path, override=False, encoding='utf-8-sig')


def enabled(name, default='1'):
    load_settings()
    return os.getenv(name, default).lower() not in {'0', 'false', 'off', 'no'}


def model_for(name):
    load_settings()
    return os.getenv(name) or os.getenv('OPENAI_MODEL') or 'gpt-4.1-mini'


def client_for(timeout=30):
    load_settings()
    from openai import OpenAI
    return OpenAI(timeout=timeout, max_retries=1)
