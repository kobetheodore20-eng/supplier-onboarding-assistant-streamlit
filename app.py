from __future__ import annotations

from html import escape
import time
from pathlib import Path

import streamlit as st

from src.extractors.file_extractor import extract_file, extract_path
from src.mapping.llm_extractor import maybe_extract_with_openai
from src.mapping.mapper import build_canonical_data, map_to_questionnaire, sectioned_answers
from src.models.schemas import load_questionnaire
from src.sample_data import ensure_sample_documents
from src.submission.answer_pack import (
    ATTESTATION_TEXT,
    answer_pack_json_bytes,
    build_answer_pack,
    review_summary_csv_text,
    simulate_ariba_submission,
)


ROOT = Path(__file__).parent
QUESTIONNAIRE_PATH = ROOT / "data/questionnaires/ariba_supplier_onboarding_v1.json"
SAMPLE_DIR = ROOT / "sample_documents"
ensure_sample_documents(SAMPLE_DIR)


st.set_page_config(page_title="ALDI Supplier Assistant", page_icon="SA", layout="wide")

st.markdown(
    """
    <style>
    :root {
        --aldi-blue: #001e60;
        --aldi-blue-2: #004f9f;
        --aldi-sky: #00a3e0;
        --aldi-red: #e30613;
        --aldi-orange: #f39200;
        --aldi-yellow: #ffde00;
        --ink: #162033;
        --muted: #64748b;
        --line: #d7dfeb;
        --paper: #eceff3;
    }
    .stApp {
        background:
            linear-gradient(180deg, rgba(0, 30, 96, 0.06), rgba(255,255,255,0) 340px),
            var(--paper);
    }
    .block-container {
        padding-top: 1.25rem;
        max-width: 1180px;
    }
    h1, h2, h3 {
        color: var(--ink);
        letter-spacing: 0;
    }
    div[data-testid="stHeader"] {
        background: rgba(236, 239, 243, 0.9);
        backdrop-filter: blur(14px);
    }
    div[data-testid="stExpander"] {
        border: 1px solid var(--line);
        border-radius: 8px;
        background: #ffffff;
        box-shadow: 0 10px 28px rgba(0, 30, 96, 0.06);
    }
    div[data-testid="stFileUploader"] section {
        border: 1.5px dashed rgba(0, 79, 159, 0.45);
        background: rgba(255, 255, 255, 0.8);
        border-radius: 8px;
    }
    .stButton > button, .stDownloadButton > button {
        border-radius: 6px;
        border: 1px solid var(--aldi-blue-2);
        background: var(--aldi-blue);
        color: white;
        font-weight: 750;
        letter-spacing: 0;
        min-height: 2.75rem;
        box-shadow: 0 10px 22px rgba(0, 30, 96, 0.18);
    }
    .stButton > button:hover, .stDownloadButton > button:hover {
        border-color: var(--aldi-sky);
        color: white;
        background: linear-gradient(90deg, var(--aldi-blue), var(--aldi-blue-2));
    }
    .stTextInput > div > div > input {
        border-radius: 6px;
        border-color: var(--line);
    }
    .brand-hero {
        position: relative;
        overflow: hidden;
        border-radius: 10px;
        background:
            linear-gradient(135deg, rgba(0,30,96,0.96) 0%, rgba(0,59,136,0.96) 48%, rgba(0,92,168,0.96) 100%),
            radial-gradient(circle at top right, rgba(0,163,224,0.28), transparent 34%);
        color: #fff;
        padding: 38px 38px 34px;
        border: 1px solid rgba(255,255,255,0.2);
        box-shadow: 0 24px 60px rgba(0, 30, 96, 0.24);
        margin-bottom: 18px;
    }
    .brand-hero:before {
        content: "";
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 8px;
        background: linear-gradient(90deg, var(--aldi-red) 0 24%, var(--aldi-orange) 24% 52%, var(--aldi-yellow) 52% 72%, var(--aldi-sky) 72% 100%);
    }
    .brand-hero:after {
        content: "";
        position: absolute;
        width: 280px;
        height: 280px;
        right: -80px;
        top: -120px;
        border: 22px solid rgba(255,255,255,0.08);
        transform: rotate(22deg);
    }
    .brand-kicker {
        color: #bfefff;
        font-weight: 800;
        font-size: 0.76rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin-bottom: 8px;
    }
    .aldi-brand-row {
        display: flex;
        align-items: center;
        gap: 18px;
        margin-bottom: 18px;
    }
    .aldi-logo {
        width: 126px;
        height: 92px;
        border-radius: 10px;
        background: #001e60;
        border: 4px solid #ffffff;
        box-shadow: 0 18px 36px rgba(0,0,0,0.22);
        overflow: hidden;
        display: grid;
        grid-template-rows: 10px 1fr;
        flex: 0 0 auto;
    }
    .aldi-logo-bars {
        display: grid;
        grid-template-columns: 24% 28% 20% 28%;
    }
    .aldi-logo-bars span:nth-child(1) { background: var(--aldi-red); }
    .aldi-logo-bars span:nth-child(2) { background: var(--aldi-orange); }
    .aldi-logo-bars span:nth-child(3) { background: var(--aldi-yellow); }
    .aldi-logo-bars span:nth-child(4) { background: var(--aldi-sky); }
    .aldi-logo-body {
        display: flex;
        align-items: center;
        justify-content: center;
        color: #ffffff;
        font-size: 2.15rem;
        font-weight: 950;
        letter-spacing: 0.03em;
        border: 3px solid #00a3e0;
        border-top: 0;
        margin: 0 7px 7px;
    }
    .aldi-lockup-title {
        color: #ffffff;
        font-weight: 900;
        font-size: 1.05rem;
        line-height: 1.2;
    }
    .aldi-lockup-subtitle {
        color: #bfefff;
        font-size: 0.82rem;
        font-weight: 750;
        margin-top: 3px;
    }
    .brand-hero h1 {
        color: #fff;
        margin: 0;
        font-size: 2.75rem;
        line-height: 1.02;
        letter-spacing: 0;
    }
    .brand-hero p {
        color: #edf7ff;
        max-width: 850px;
        margin: 12px 0 0;
        font-size: 1.02rem;
    }
    .hero-grid {
        display: grid;
        grid-template-columns: minmax(0, 1.35fr) minmax(300px, 0.65fr);
        gap: 24px;
        align-items: end;
        position: relative;
        z-index: 1;
    }
    .hero-panel {
        background: rgba(255,255,255,0.1);
        border: 1px solid rgba(255,255,255,0.2);
        border-radius: 8px;
        padding: 16px;
        box-shadow: inset 0 0 30px rgba(255,255,255,0.04);
    }
    .hero-panel-title {
        color: #bfefff;
        font-size: 0.72rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        font-weight: 850;
        margin-bottom: 10px;
    }
    .hero-flow {
        display: grid;
        grid-template-columns: 1fr;
        gap: 8px;
    }
    .hero-flow-step {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        color: #fff;
        background: rgba(255,255,255,0.09);
        border: 1px solid rgba(255,255,255,0.14);
        border-radius: 7px;
        padding: 9px 10px;
        font-size: 0.84rem;
        font-weight: 750;
    }
    .hero-flow-step span {
        color: #ffde00;
        font-weight: 900;
    }
    .brand-pill-row {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 18px;
    }
    .brand-pill {
        border: 1px solid rgba(255,255,255,0.28);
        background: rgba(255,255,255,0.1);
        color: #fff;
        padding: 6px 10px;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 700;
    }
    .quiet-panel {
        background: #fff;
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 18px;
        box-shadow: 0 14px 34px rgba(0, 30, 96, 0.07);
    }
    .helper-note {
        color: var(--muted);
        font-size: 0.9rem;
        line-height: 1.45;
    }
    .section-title {
        display: flex;
        align-items: center;
        gap: 10px;
        margin: 26px 0 12px;
    }
    .demo-band {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 12px;
        margin: 8px 0 18px;
    }
    .demo-card {
        background: #fff;
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 15px;
        min-height: 108px;
        box-shadow: 0 14px 34px rgba(0, 30, 96, 0.08);
        position: relative;
        overflow: hidden;
    }
    .demo-card:before {
        content: "";
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 5px;
        background: var(--accent, var(--aldi-blue));
    }
    .demo-card-title {
        color: var(--ink);
        font-size: 0.94rem;
        font-weight: 850;
        margin-bottom: 8px;
    }
    .demo-card-text {
        color: var(--muted);
        font-size: 0.84rem;
        line-height: 1.35;
    }
    .source-strip {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 10px;
        margin-top: 10px;
    }
    .source-file {
        background: #fff;
        border: 1px solid #d9e2ee;
        border-radius: 8px;
        padding: 12px;
        box-shadow: 0 10px 22px rgba(0,30,96,0.06);
    }
    .source-type {
        color: var(--muted);
        font-size: 0.68rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        font-weight: 850;
    }
    .source-name {
        color: var(--ink);
        margin-top: 4px;
        font-size: 0.86rem;
        font-weight: 800;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .answer-card {
        background: #fff;
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 13px 14px;
        margin-bottom: 10px;
        box-shadow: 0 10px 22px rgba(0,30,96,0.05);
    }
    .answer-question {
        color: var(--ink);
        font-weight: 850;
        font-size: 0.9rem;
        margin-bottom: 6px;
    }
    .answer-meta {
        color: var(--muted);
        font-size: 0.78rem;
        margin-top: 5px;
    }
    .review-row {
        border: 1px solid var(--line);
        border-radius: 8px;
        background: #fff;
        padding: 13px 14px;
        margin: 0 0 12px;
        box-shadow: 0 10px 22px rgba(0,30,96,0.045);
    }
    .review-top {
        display: flex;
        justify-content: space-between;
        gap: 14px;
        align-items: flex-start;
        margin-bottom: 8px;
    }
    .review-question {
        color: var(--ink);
        font-weight: 850;
        line-height: 1.25;
    }
    .review-source {
        color: var(--muted);
        font-size: 0.8rem;
        margin: 4px 0 0;
    }
    .answer-value {
        color: var(--ink);
        background: #f8fafc;
        border: 1px solid #d9e2ee;
        border-radius: 6px;
        padding: 8px 10px;
        font-size: 0.86rem;
        font-weight: 750;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .priority-board {
        display: grid;
        grid-template-columns: 1.15fr 1fr 1fr;
        gap: 12px;
        margin: 10px 0 16px;
    }
    .priority-column {
        background: #fff;
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 14px;
        box-shadow: 0 14px 34px rgba(0,30,96,0.08);
        min-height: 220px;
    }
    .priority-column h3 {
        margin: 0 0 4px;
        font-size: 1rem;
        color: var(--ink);
    }
    .priority-column p {
        margin: 0 0 12px;
        color: var(--muted);
        font-size: 0.82rem;
    }
    .priority-card {
        border-radius: 7px;
        border: 1px solid #d9e2ee;
        background: #f8fafc;
        padding: 10px;
        margin-bottom: 8px;
    }
    .priority-card.missing {
        border-color: rgba(227,6,19,0.28);
        background: rgba(227,6,19,0.055);
    }
    .priority-card.medium {
        border-color: rgba(243,146,0,0.34);
        background: rgba(243,146,0,0.08);
    }
    .priority-card.low {
        border-color: rgba(227,6,19,0.28);
        background: rgba(227,6,19,0.055);
    }
    .priority-question {
        color: var(--ink);
        font-weight: 850;
        font-size: 0.84rem;
        line-height: 1.25;
    }
    .priority-answer {
        color: #475569;
        margin-top: 6px;
        font-size: 0.8rem;
        line-height: 1.3;
    }
    .priority-source {
        color: #64748b;
        margin-top: 7px;
        font-size: 0.72rem;
        font-weight: 700;
    }
    .all-good-card {
        background: linear-gradient(135deg, rgba(15,123,61,0.1), rgba(0,163,224,0.08));
        border: 1px solid rgba(15,123,61,0.22);
        border-radius: 8px;
        padding: 14px;
        color: #17412a;
        font-weight: 800;
    }
    .section-index {
        width: 30px;
        height: 30px;
        border-radius: 6px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        background: var(--aldi-blue);
        color: #fff;
        font-size: 0.84rem;
        font-weight: 850;
        box-shadow: inset 0 -4px 0 rgba(0,0,0,0.12);
    }
    .section-title h2 {
        margin: 0;
        font-size: 1.28rem;
    }
    .metric-tile {
        border-radius: 8px;
        background: #fff;
        border: 1px solid var(--line);
        box-shadow: 0 14px 34px rgba(0, 30, 96, 0.08);
        padding: 16px 16px 14px;
        min-height: 104px;
        position: relative;
        overflow: hidden;
    }
    .metric-tile:before {
        content: "";
        position: absolute;
        left: 0;
        top: 0;
        bottom: 0;
        width: 6px;
        background: var(--accent, var(--aldi-blue-2));
    }
    .metric-label {
        color: var(--muted);
        font-size: 0.78rem;
        font-weight: 800;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    .metric-value {
        color: var(--ink);
        font-size: 1.9rem;
        line-height: 1.1;
        margin-top: 8px;
        font-weight: 850;
    }
    .metric-note {
        color: var(--muted);
        font-size: 0.82rem;
        margin-top: 5px;
    }
    .confidence-high {
        color: #0f7b3d;
        background: rgba(15, 123, 61, 0.1);
        border: 1px solid rgba(15, 123, 61, 0.24);
        padding: 3px 8px;
        border-radius: 999px;
        font-weight: 850;
        font-size: 0.76rem;
    }
    .confidence-medium {
        color: #9a5a00;
        background: rgba(243, 146, 0, 0.14);
        border: 1px solid rgba(243, 146, 0, 0.35);
        padding: 3px 8px;
        border-radius: 999px;
        font-weight: 850;
        font-size: 0.76rem;
    }
    .confidence-low, .confidence-missing {
        color: #b3261e;
        background: rgba(227, 6, 19, 0.1);
        border: 1px solid rgba(227, 6, 19, 0.26);
        padding: 3px 8px;
        border-radius: 999px;
        font-weight: 850;
        font-size: 0.76rem;
    }
    .agent-shell {
        background:
            linear-gradient(90deg, rgba(227,6,19,0.18), rgba(243,146,0,0.12), rgba(255,222,0,0.12), rgba(0,163,224,0.16)),
            radial-gradient(circle at top right, rgba(0,163,224,0.24), transparent 30%),
            linear-gradient(135deg, #020817, #001e60 74%, #004f9f);
        border-radius: 10px;
        border: 1px solid rgba(255,255,255,0.16);
        box-shadow: 0 28px 70px rgba(0, 30, 96, 0.34);
        padding: 22px;
        color: #eaf6ff;
        margin-top: 12px;
    }
    .agent-shell h3 {
        color: #fff;
        margin: 0 0 6px;
        font-size: 1.45rem;
    }
    .agent-subtitle {
        color: #b9d9f2;
        margin-bottom: 16px;
        font-size: 0.92rem;
    }
    .agent-grid {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 10px;
        margin: 12px 0 16px;
    }
    .agent-stat {
        background: rgba(255,255,255,0.08);
        border: 1px solid rgba(255,255,255,0.14);
        border-radius: 8px;
        padding: 12px;
    }
    .agent-stat span {
        display: block;
        color: #b9d9f2;
        font-size: 0.7rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        font-weight: 800;
    }
    .agent-stat strong {
        display: block;
        color: #fff;
        margin-top: 5px;
        font-size: 1.28rem;
    }
    .handoff-progress {
        background: rgba(255,255,255,0.08);
        border: 1px solid rgba(255,255,255,0.16);
        border-radius: 8px;
        padding: 14px;
        min-height: 250px;
        box-shadow: inset 0 0 28px rgba(255,255,255,0.04);
    }
    .handoff-step-card {
        border: 1px solid rgba(255,255,255,0.14);
        background: rgba(255,255,255,0.075);
        border-radius: 8px;
        padding: 12px;
        margin-bottom: 10px;
    }
    .handoff-step-card.active {
        background: rgba(0,163,224,0.18);
        border-color: rgba(0,163,224,0.42);
        box-shadow: 0 0 0 3px rgba(0,163,224,0.12);
    }
    .handoff-step-card.done {
        background: rgba(15,123,61,0.16);
        border-color: rgba(127,240,164,0.34);
    }
    .handoff-step-title {
        color: #fff;
        font-weight: 900;
        font-size: 0.92rem;
    }
    .handoff-step-text {
        color: #cde4f8;
        margin-top: 4px;
        font-size: 0.82rem;
        line-height: 1.35;
    }
    .handoff-step-tag {
        display: inline-block;
        color: #001e60;
        background: #ffde00;
        border-radius: 999px;
        padding: 3px 8px;
        margin-bottom: 8px;
        font-size: 0.68rem;
        font-weight: 900;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    .agent-warning {
        margin-top: 12px;
        border-left: 5px solid var(--aldi-orange);
        background: rgba(255,255,255,0.08);
        padding: 10px 12px;
        border-radius: 6px;
        color: #ffe7c0;
        font-size: 0.88rem;
    }
    .agent-stage {
        display: grid;
        grid-template-columns: minmax(0, 1.45fr) minmax(310px, 0.7fr);
        gap: 16px;
        margin-top: 14px;
    }
    .agent-cinema {
        border-radius: 12px;
        background:
            linear-gradient(90deg, rgba(227,6,19,0.9), rgba(243,146,0,0.88), rgba(255,222,0,0.84), rgba(0,163,224,0.9));
        padding: 3px;
        box-shadow: 0 30px 80px rgba(0,0,0,0.28);
    }
    .agent-cinema-inner {
        background: #071426;
        border-radius: 10px;
        padding: 12px;
    }
    .mock-browser {
        position: relative;
        overflow: hidden;
        background: #eef3f8;
        border: 1px solid rgba(255,255,255,0.18);
        border-radius: 10px;
        box-shadow: 0 18px 52px rgba(0,0,0,0.25);
        min-height: 560px;
    }
    .mock-browser-bar {
        display: flex;
        align-items: center;
        gap: 8px;
        height: 46px;
        padding: 0 14px;
        background: linear-gradient(180deg, #f9fbfe, #dfe8f3);
        border-bottom: 1px solid #cbd7e5;
    }
    .browser-dot {
        width: 10px;
        height: 10px;
        border-radius: 99px;
        display: inline-block;
    }
    .browser-address {
        flex: 1;
        background: #fff;
        border: 1px solid #c9d6e5;
        border-radius: 999px;
        color: #60708a;
        padding: 6px 12px;
        font-size: 0.76rem;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .mock-ariba-top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        background: linear-gradient(90deg, #1e2f47, #263e5d);
        color: #fff;
        padding: 12px 18px;
    }
    .mock-ariba-brand {
        font-weight: 850;
        letter-spacing: 0;
    }
    .mock-ariba-nav {
        color: #c7d6e7;
        font-size: 0.78rem;
    }
    .mock-content {
        display: grid;
        grid-template-columns: 220px 1fr;
        min-height: 472px;
        background: #f5f7fa;
    }
    .mock-sidebar {
        background: #ffffff;
        border-right: 1px solid #d9e2ee;
        padding: 16px 14px;
    }
    .mock-side-item {
        padding: 9px 10px;
        border-radius: 6px;
        color: #526173;
        font-size: 0.8rem;
        font-weight: 700;
        margin-bottom: 5px;
    }
    .mock-side-item.active {
        background: rgba(0,79,159,0.1);
        color: #004f9f;
        border-left: 4px solid #00a3e0;
    }
    .mock-form {
        padding: 18px;
    }
    .mock-form-header {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        gap: 14px;
        margin-bottom: 14px;
    }
    .mock-form-title {
        color: #1b293d;
        font-size: 1.08rem;
        font-weight: 850;
    }
    .mock-form-subtitle {
        color: #64748b;
        font-size: 0.8rem;
        margin-top: 3px;
    }
    .mock-status-pill {
        background: #fff3c4;
        color: #755600;
        border: 1px solid #f3d05d;
        border-radius: 999px;
        padding: 6px 10px;
        font-size: 0.72rem;
        font-weight: 850;
        white-space: nowrap;
    }
    .mock-fields {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 9px;
    }
    .mock-field {
        background: #fff;
        border: 1px solid #d8e2ef;
        border-radius: 8px;
        padding: 10px;
        min-height: 78px;
        box-shadow: 0 8px 18px rgba(24,39,75,0.04);
    }
    .mock-field.active {
        border-color: #00a3e0;
        box-shadow: 0 0 0 3px rgba(0,163,224,0.16), 0 12px 24px rgba(0,30,96,0.08);
    }
    .mock-label {
        color: #536174;
        font-size: 0.7rem;
        text-transform: uppercase;
        font-weight: 850;
        letter-spacing: 0.04em;
        margin-bottom: 6px;
        min-height: 22px;
    }
    .mock-value {
        border: 1px solid #ccd8e8;
        background: #f8fafc;
        border-radius: 6px;
        color: #172033;
        padding: 8px 9px;
        min-height: 34px;
        font-size: 0.84rem;
        font-weight: 750;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .mock-value.empty {
        color: #9aa7b8;
        font-weight: 650;
    }
    .evidence-chip {
        display: inline-block;
        margin-top: 7px;
        max-width: 100%;
        color: #005d87;
        background: rgba(0,163,224,0.1);
        border: 1px solid rgba(0,163,224,0.24);
        border-radius: 999px;
        padding: 3px 8px;
        font-size: 0.68rem;
        font-weight: 800;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .agent-cursor {
        position: absolute;
        right: 32px;
        bottom: 34px;
        background: #001e60;
        color: #fff;
        border: 2px solid #ffde00;
        border-radius: 999px;
        padding: 8px 12px;
        font-size: 0.78rem;
        font-weight: 850;
        box-shadow: 0 12px 28px rgba(0,30,96,0.24);
    }
    .typing-ribbon {
        position: absolute;
        left: 18px;
        right: 18px;
        bottom: 18px;
        background: rgba(255,255,255,0.94);
        border: 1px solid #cbd7e5;
        border-radius: 9px;
        padding: 10px 12px;
        color: #172033;
        box-shadow: 0 14px 34px rgba(0,30,96,0.16);
        display: flex;
        justify-content: space-between;
        gap: 12px;
        align-items: center;
        font-size: 0.82rem;
        font-weight: 800;
    }
    .typing-ribbon span {
        color: #004f9f;
    }
    .agent-pulse {
        display: inline-block;
        width: 8px;
        height: 8px;
        border-radius: 99px;
        background: #7ff0a4;
        margin-right: 7px;
        box-shadow: 0 0 0 0 rgba(127,240,164,0.8);
        animation: pulse 1.1s infinite;
    }
    @keyframes pulse {
        0% { box-shadow: 0 0 0 0 rgba(127,240,164,0.7); }
        70% { box-shadow: 0 0 0 9px rgba(127,240,164,0); }
        100% { box-shadow: 0 0 0 0 rgba(127,240,164,0); }
    }
    .agent-done-card {
        background: linear-gradient(135deg, rgba(15,123,61,0.16), rgba(0,163,224,0.12));
        border: 1px solid rgba(127,240,164,0.38);
        border-radius: 8px;
        color: #ecfff2;
        padding: 12px;
        margin-top: 12px;
    }
    .handoff-map {
        display: grid;
        grid-template-columns: 0.9fr 1.1fr 0.9fr;
        gap: 12px;
        margin-bottom: 14px;
    }
    .handoff-node {
        background: rgba(255,255,255,0.08);
        border: 1px solid rgba(255,255,255,0.16);
        border-radius: 8px;
        padding: 12px;
    }
    .handoff-node strong {
        display: block;
        color: #fff;
        font-size: 0.92rem;
        margin-bottom: 6px;
    }
    .handoff-node span {
        color: #b9d9f2;
        font-size: 0.78rem;
        line-height: 1.35;
    }
    .receipt-panel {
        background: linear-gradient(135deg, #ffffff, #f6fbff);
        border: 1px solid #cfe2f3;
        border-radius: 8px;
        padding: 14px;
        box-shadow: 0 14px 32px rgba(0,30,96,0.09);
    }
    .success-panel {
        background: linear-gradient(135deg, rgba(15,123,61,0.12), rgba(0,163,224,0.1));
        border: 1px solid rgba(15,123,61,0.24);
        border-radius: 8px;
        padding: 16px;
        color: #17412a;
        font-weight: 800;
    }
    .receipt-title {
        color: var(--muted);
        text-transform: uppercase;
        letter-spacing: 0.08em;
        font-size: 0.72rem;
        font-weight: 850;
    }
    .receipt-id {
        color: var(--aldi-blue);
        font-size: 1.35rem;
        font-weight: 900;
        margin-top: 6px;
    }
    @media (max-width: 760px) {
        .brand-hero { padding: 24px 20px; }
        .brand-hero h1 { font-size: 2rem; }
        .aldi-brand-row { align-items: flex-start; gap: 12px; }
        .aldi-logo { width: 96px; height: 74px; }
        .aldi-logo-body { font-size: 1.55rem; }
        .agent-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        .agent-stage { grid-template-columns: 1fr; }
        .mock-content { grid-template-columns: 1fr; }
        .mock-sidebar { display: none; }
        .mock-fields { grid-template-columns: 1fr; }
        .hero-grid, .demo-band, .source-strip, .handoff-map, .priority-board { grid-template-columns: 1fr; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="brand-hero">
      <div class="hero-grid">
        <div>
          <div class="aldi-brand-row">
            <div class="aldi-logo" aria-label="ALDI">
              <div class="aldi-logo-bars"><span></span><span></span><span></span><span></span></div>
              <div class="aldi-logo-body">ALDI</div>
            </div>
            <div>
              <div class="brand-kicker">Supplier onboarding made easier</div>
              <div class="aldi-lockup-title">ALDI Supplier Portal</div>
              <div class="aldi-lockup-subtitle">Document-assisted onboarding</div>
            </div>
          </div>
          <h1>ALDI Supplier Assistant</h1>
          <p>Upload the documents you already have. The assistant prepares your onboarding answers, highlights anything that needs attention, and lets you confirm everything before it is sent on.</p>
          <div class="brand-pill-row">
            <div class="brand-pill">Less re-keying</div>
            <div class="brand-pill">Evidence kept with answers</div>
            <div class="brand-pill">You stay in control</div>
            <div class="brand-pill">Ready for Ariba</div>
          </div>
        </div>
        <div class="hero-panel">
          <div class="hero-panel-title">Your submission journey</div>
          <div class="hero-flow">
            <div class="hero-flow-step">Upload documents <span>01</span></div>
            <div class="hero-flow-step">Assistant prepares answers <span>02</span></div>
            <div class="hero-flow-step">You check exceptions <span>03</span></div>
            <div class="hero-flow-step">Send to Ariba <span>04</span></div>
          </div>
        </div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)


def init_state() -> None:
    st.session_state.setdefault("extractions", [])
    st.session_state.setdefault("canonical", None)
    st.session_state.setdefault("proposals", [])
    st.session_state.setdefault("final_answers", {})
    st.session_state.setdefault("pack", None)


def process_uploads(uploaded_files, include_samples: bool) -> None:
    extractions = []
    if include_samples:
        for path in sorted(SAMPLE_DIR.glob("*")):
            if path.suffix.lower() in {".csv", ".xlsx", ".txt", ".pdf"}:
                extractions.append(extract_path(path))
    for uploaded in uploaded_files:
        extractions.append(extract_file(uploaded, uploaded.name))

    canonical = maybe_extract_with_openai(extractions) or build_canonical_data(extractions)
    questionnaire = load_questionnaire(QUESTIONNAIRE_PATH)
    proposals = map_to_questionnaire(canonical, questionnaire)
    st.session_state.extractions = extractions
    st.session_state.canonical = canonical
    st.session_state.proposals = proposals
    st.session_state.final_answers = {proposal.field_id: proposal.proposed_answer for proposal in proposals}
    st.session_state.pack = None


def confidence_badge(confidence: str) -> str:
    return f"<span class='confidence-{confidence}'>{confidence.upper()}</span>"


def section_title(index: int, title: str) -> None:
    st.markdown(
        f"""
        <div class="section-title">
          <div class="section-index">{index:02d}</div>
          <h2>{title}</h2>
        </div>
        """,
        unsafe_allow_html=True,
    )


def metric_tile(label: str, value: object, note: str, accent: str) -> None:
    st.markdown(
        f"""
        <div class="metric-tile" style="--accent:{accent}">
          <div class="metric-label">{label}</div>
          <div class="metric-value">{value}</div>
          <div class="metric-note">{note}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def demo_card(title: str, text: str, accent: str) -> None:
    st.markdown(
        f"""
        <div class="demo-card" style="--accent:{accent}">
          <div class="demo-card-title">{title}</div>
          <div class="demo-card-text">{text}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def source_strip(extractions: list) -> None:
    cards = []
    for extraction in extractions[:4]:
        cards.append(
            f"""
            <div class="source-file">
              <div class="source-type">{escape(extraction.file_type.upper())}</div>
              <div class="source-name">{escape(extraction.filename)}</div>
            </div>
            """
        )
    st.markdown(f"<div class='source-strip'>{''.join(cards)}</div>", unsafe_allow_html=True)


def document_summary(extractions: list) -> None:
    st.markdown("<div class='quiet-panel'>", unsafe_allow_html=True)
    st.markdown("**Documents used for your draft**")
    st.caption("These files were read to prepare your answers. You do not need to review every extracted line.")
    source_strip(extractions)
    st.markdown("</div>", unsafe_allow_html=True)


def answer_preview_card(answer) -> None:
    value = escape(answer.proposed_answer or "Missing - supplier review required")
    source = escape(answer.source_document or "No source found")
    st.markdown(
        f"""
        <div class="answer-card">
          <div class="answer-question">{escape(answer.question_text)} {confidence_badge(answer.confidence)}</div>
          <div class="answer-value">{value}</div>
          <div class="answer-meta">Evidence: {source}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def priority_card(answer, kind: str) -> str:
    value = escape(answer.proposed_answer or "No answer found yet")
    source = escape(answer.source_document or "Needs your input")
    return f"""
    <div class="priority-card {kind}">
      <div class="priority-question">{escape(answer.question_text)}</div>
      <div class="priority-answer">{value}</div>
      <div class="priority-source">Evidence: {source}</div>
    </div>
    """


def priority_column(title: str, help_text: str, answers: list, kind: str) -> str:
    if answers:
        cards = "".join(priority_card(answer, kind) for answer in answers[:5])
    else:
        cards = '<div class="all-good-card">Nothing urgent here.</div>'
    return f"""
    <div class="priority-column">
      <h3>{title}</h3>
      <p>{help_text}</p>
      {cards}
    </div>
    """


def review_priority_board(proposals: list) -> None:
    missing = [answer for answer in proposals if answer.confidence == "missing"]
    low = [answer for answer in proposals if answer.confidence == "low"]
    medium = [answer for answer in proposals if answer.confidence == "medium"]
    html = f"""
    <div class="priority-board">
      {priority_column("Needs your answer", "We could not find this in the files.", missing, "missing")}
      {priority_column("Please check carefully", "We found something, but it may not fully match.", low, "low")}
      {priority_column("Quick review", "Likely correct, but worth a glance.", medium, "medium")}
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


def demo_answer_fields(pack) -> list:
    preferred_ids = [
        "legal.company_name",
        "tax.vat_number",
        "contact.primary_contact_email",
        "address.country",
        "site.factory_name",
        "product.product_name",
        "product.ingredients_or_materials",
        "certificates.brcgs.valid_until",
        "insurance.coverage_amount",
        "packaging.material",
    ]
    by_id = {answer.field_id: answer for answer in pack.answers}
    selected = [by_id[field_id] for field_id in preferred_ids if field_id in by_id]
    if len(selected) < 8:
        selected.extend([answer for answer in pack.answers if answer.final_answer and answer not in selected])
    return selected[:10]


def mock_ariba_screen_html(pack, filled_count: int, submission_id: str, phase: str) -> str:
    fields = demo_answer_fields(pack)
    field_cards = []
    active_question = "Opening supplier workspace"
    for index, answer in enumerate(fields):
        filled = index < filled_count and bool(answer.final_answer)
        active = index == filled_count and phase == "filling"
        if active:
            active_question = answer.question_text
        value = escape(answer.final_answer if filled else "Waiting for agent...")
        source = escape(answer.source_document or "supplier review")
        question = escape(answer.question_text)
        field_cards.append(
            f"""
            <div class="mock-field {'active' if active else ''}">
              <div class="mock-label">{question}</div>
              <div class="mock-value {'empty' if not filled else ''}">{value}</div>
              <div class="evidence-chip">{'Evidence: ' + source if filled else 'Evidence pending'}</div>
            </div>
            """
        )
    status = "Draft in progress"
    cursor_text = "Agent typing"
    if phase == "login":
        status = "Opening questionnaire"
        cursor_text = "Opening Ariba"
    elif phase == "validate":
        status = "Validation running"
        cursor_text = "Running validation"
    elif phase == "submit":
        status = f"Submitted {submission_id}"
        cursor_text = "Submission complete"
        active_question = "Submission receipt created"

    return f"""
    <div class="agent-cinema">
      <div class="agent-cinema-inner">
        <div class="mock-browser">
          <div class="mock-browser-bar">
            <span class="browser-dot" style="background:#e30613"></span>
            <span class="browser-dot" style="background:#f39200"></span>
            <span class="browser-dot" style="background:#0f7b3d"></span>
            <div class="browser-address">https://supplier.ariba.company/Sourcing.aw/ad/aod/answerQuestionnaire</div>
          </div>
          <div class="mock-ariba-top">
            <div class="mock-ariba-brand">SAP Ariba | Supplier Lifecycle</div>
            <div class="mock-ariba-nav">Supplier registration workspace</div>
          </div>
          <div class="mock-content">
            <div class="mock-sidebar">
              <div class="mock-side-item active">Registration</div>
              <div class="mock-side-item">Legal Entity</div>
              <div class="mock-side-item">Tax & VAT</div>
              <div class="mock-side-item">Product</div>
              <div class="mock-side-item">Certificates</div>
              <div class="mock-side-item">Insurance</div>
              <div class="mock-side-item">Review</div>
            </div>
            <div class="mock-form">
              <div class="mock-form-header">
                <div>
                  <div class="mock-form-title">Supplier Onboarding Questionnaire</div>
                  <div class="mock-form-subtitle">Your reviewed answers are being placed into the supplier questionnaire.</div>
                </div>
                <div class="mock-status-pill">{status}</div>
              </div>
              <div class="mock-fields">{''.join(field_cards)}</div>
            </div>
          </div>
          <div class="typing-ribbon"><div><span>Now entering:</span> {escape(active_question)}</div><div>{filled_count}/{len(fields)} answers</div></div>
          <div class="agent-cursor"><span class="agent-pulse"></span>{cursor_text}</div>
        </div>
      </div>
    </div>
    """


def handoff_progress_html(active_index: int) -> str:
    steps = [
        ("Review confirmed", "Your attestation and final answers are checked before the handoff starts."),
        ("Answers placed", "Reviewed supplier details are entered into the onboarding questionnaire."),
        ("Evidence linked", "Supporting documents stay attached to the answers they support."),
        ("Receipt created", "A submission receipt is prepared for your records."),
    ]
    cards = []
    for index, (title, text) in enumerate(steps):
        if index < active_index:
            state = "done"
            tag = "Complete"
        elif index == active_index:
            state = "active"
            tag = "In progress"
        else:
            state = ""
            tag = "Next"
        cards.append(
            f"""
            <div class="handoff-step-card {state}">
              <div class="handoff-step-tag">{tag}</div>
              <div class="handoff-step-title">{title}</div>
              <div class="handoff-step-text">{text}</div>
            </div>
            """
        )
    return f"<div class='handoff-progress'>{''.join(cards)}</div>"


def render_agent_shell(pack, submission_id: str, path: Path) -> None:
    answered_count = len([answer for answer in pack.answers if answer.final_answer])
    evidence_count = len([answer for answer in pack.answers if answer.source_document])
    reviewed_count = len([answer for answer in pack.answers if answer.requires_supplier_review])
    st.markdown(
        f"""
        <div class="agent-shell">
          <h3>Sending your confirmed answers</h3>
          <div class="agent-subtitle">A guided handoff places your reviewed answers into the supplier questionnaire and creates a receipt for your records.</div>
          <div class="handoff-map">
            <div class="handoff-node"><strong>Your documents</strong><span>Your supplier files stay attached as supporting evidence.</span></div>
            <div class="handoff-node"><strong>Confirmed answers</strong><span>{answered_count} answers are ready after your review.</span></div>
            <div class="handoff-node"><strong>Supplier questionnaire</strong><span>The handoff prepares the questionnaire record and receipt.</span></div>
          </div>
          <div class="agent-grid">
            <div class="agent-stat"><span>Destination</span><strong>Ariba</strong></div>
            <div class="agent-stat"><span>Answers</span><strong>{answered_count}</strong></div>
            <div class="agent-stat"><span>Evidence</span><strong>{evidence_count}</strong></div>
            <div class="agent-stat"><span>Checked</span><strong>{reviewed_count}</strong></div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    progress = st.progress(0)
    st.markdown('<div class="agent-stage">', unsafe_allow_html=True)
    screen_col, console_col = st.columns([1.45, 0.75])
    with screen_col:
        screen = st.empty()
    with console_col:
        progress_cards = st.empty()
        st.markdown(
            """
            <div class="agent-done-card">
              <strong>Preview handoff</strong><br>
              This screen shows the handoff pattern. It does not contact a live SAP system.
            </div>
            """,
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)

    demo_fields = demo_answer_fields(pack)
    timeline = [
        ("login", 0, 0, 0.8),
        ("filling", 1, 1, 0.42),
        ("filling", 2, 1, 0.42),
        ("filling", 3, 1, 0.42),
        ("filling", 4, 1, 0.42),
        ("filling", 5, 1, 0.42),
        ("filling", 6, 1, 0.42),
        ("filling", 7, 2, 0.42),
        ("filling", min(8, len(demo_fields)), 2, 0.42),
        ("filling", len(demo_fields), 2, 0.42),
        ("validate", len(demo_fields), 3, 0.85),
        ("submit", len(demo_fields), 4, 0.85),
    ]
    for frame_index, (phase, filled_count, active_step, pause) in enumerate(timeline, start=1):
        screen.markdown(mock_ariba_screen_html(pack, filled_count, submission_id, phase), unsafe_allow_html=True)
        progress_cards.markdown(handoff_progress_html(active_step), unsafe_allow_html=True)
        progress.progress(frame_index / len(timeline))
        time.sleep(pause)
    st.success(f"Submission receipt created: {submission_id}")
    receipt_col, file_col = st.columns([1, 2])
    with receipt_col:
        st.markdown(
            f"""
            <div class="receipt-panel">
              <div class="receipt-title">Submission receipt</div>
              <div class="receipt-id">{submission_id}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with file_col:
        st.markdown(
            """
            <div class="success-panel">
              Your confirmed answers have been packaged with evidence and an audit receipt. You can download the records below for your own files.
            </div>
            """,
            unsafe_allow_html=True,
        )


init_state()
questionnaire = load_questionnaire(QUESTIONNAIRE_PATH)

st.markdown(
    """
    <div class="demo-band">
      <div class="demo-card" style="--accent:#001e60"><div class="demo-card-title">Use your existing files</div><div class="demo-card-text">Upload supplier profiles, certificates, insurance notes, product specs, spreadsheets, or PDFs.</div></div>
      <div class="demo-card" style="--accent:#00a3e0"><div class="demo-card-title">Answers are prepared</div><div class="demo-card-text">The assistant drafts the questionnaire and keeps evidence alongside each answer.</div></div>
      <div class="demo-card" style="--accent:#f39200"><div class="demo-card-title">Only review what matters</div><div class="demo-card-text">Missing and uncertain answers are brought to the top so you can finish faster.</div></div>
      <div class="demo-card" style="--accent:#e30613"><div class="demo-card-title">You confirm accuracy</div><div class="demo-card-text">Nothing is sent until you review, edit, and confirm the information.</div></div>
    </div>
    """,
    unsafe_allow_html=True,
)

section_title(1, "Upload Your Documents")
with st.container():
    upload_col, action_col = st.columns([2, 1])
    with upload_col:
        uploaded_files = st.file_uploader("Add your files", type=["pdf", "xlsx", "csv", "txt"], accept_multiple_files=True)
        include_samples = st.checkbox("Use example supplier documents", value=True)
    with action_col:
        st.markdown("<br>", unsafe_allow_html=True)
        process_clicked = st.button("Prepare My Answers", type="primary", use_container_width=True)
        st.caption("Supported files: PDF, Excel, CSV, and TXT.")
    if process_clicked:
        if not uploaded_files and not include_samples:
            st.warning("Upload at least one document or use the included sample documents.")
        else:
            with st.spinner("Reading your documents and preparing answers..."):
                process_uploads(uploaded_files, include_samples)
            st.success("Your prepared answers are ready to review.")

if st.session_state.extractions:
    high_count = len([proposal for proposal in st.session_state.proposals if proposal.confidence == "high"])
    medium_count = len([proposal for proposal in st.session_state.proposals if proposal.confidence == "medium"])
    missing_count = len([proposal for proposal in st.session_state.proposals if proposal.confidence in {"low", "missing"}])
    required_count = len([field for field in questionnaire.fields if field.required])
    metric_cols = st.columns(4)
    with metric_cols[0]:
        metric_tile("Files used", len(st.session_state.extractions), "Your uploaded documents", "#00a3e0")
    with metric_cols[1]:
        metric_tile("Answers prepared", len(st.session_state.proposals), f"{required_count} required questions", "#001e60")
    with metric_cols[2]:
        metric_tile("High confidence", high_count, f"{medium_count} medium confidence", "#0f7b3d")
    with metric_cols[3]:
        metric_tile("Needs review", missing_count, "Low or missing evidence", "#e30613")

    section_title(2, "What Needs Your Attention")
    review_priority_board(st.session_state.proposals)
    with st.expander("Documents used", expanded=False):
        document_summary(st.session_state.extractions)

if st.session_state.proposals:
    section_title(3, "Prepared Answers")
    preview_answers = [answer for answer in st.session_state.proposals if answer.proposed_answer][:6]
    card_cols = st.columns(3)
    for index, answer in enumerate(preview_answers):
        with card_cols[index % 3]:
            answer_preview_card(answer)
    with st.expander("View more prepared answers", expanded=False):
        extra_answers = [answer for answer in st.session_state.proposals if answer.proposed_answer][6:18]
        if extra_answers:
            extra_cols = st.columns(2)
            for index, answer in enumerate(extra_answers):
                with extra_cols[index % 2]:
                    answer_preview_card(answer)
        else:
            st.caption("No additional prepared answers yet.")

    section_title(4, "Review And Edit")
    sections = sectioned_answers(questionnaire, st.session_state.proposals)
    for section, proposals in sections.items():
        with st.expander(section, expanded=section in {"Supplier legal entity", "Tax/VAT", "Product information"}):
            for proposal in proposals:
                st.markdown(
                    f"""
                    <div class="review-row">
                      <div class="review-top">
                        <div>
                          <div class="review-question">{escape(proposal.question_text)}</div>
                          <div class="review-source">Evidence: {escape(proposal.source_document or 'Needs your answer')}</div>
                        </div>
                        <div>{confidence_badge(proposal.confidence)}</div>
                      </div>
                    """,
                    unsafe_allow_html=True,
                )
                st.session_state.final_answers[proposal.field_id] = st.text_input(
                    "Your answer",
                    value=st.session_state.final_answers.get(proposal.field_id, proposal.proposed_answer),
                    key=f"answer_{proposal.field_id}",
                    label_visibility="collapsed",
                )
                st.markdown("</div>", unsafe_allow_html=True)

    section_title(5, "Attestation")
    attested_by = st.text_input("Your name", value=st.session_state.get("attested_by", "Supplier Reviewer"))
    attested = st.checkbox(ATTESTATION_TEXT)

    section_title(6, "Send Your Submission")
    export_col, agent_col = st.columns([1, 1])
    with export_col:
        if st.button("Prepare Submission", type="primary", use_container_width=True):
            try:
                st.session_state.pack = build_answer_pack(
                    questionnaire.version,
                    st.session_state.proposals,
                    st.session_state.final_answers,
                    attested=attested,
                    attested_by=attested_by,
                )
                st.success("Your submission is ready.")
            except Exception as exc:
                st.error(str(exc))

    if st.session_state.pack:
        with export_col:
            st.download_button(
                "Download submission record",
                data=answer_pack_json_bytes(st.session_state.pack),
                file_name="supplier_submission_record.json",
                mime="application/json",
                use_container_width=True,
            )
            st.download_button(
                "Download review summary",
                data=review_summary_csv_text(st.session_state.pack).encode("utf-8"),
                file_name="review_summary.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with agent_col:
            run_agent = st.button("Send To Ariba", use_container_width=True)
        if run_agent:
            submission_id, path = simulate_ariba_submission(st.session_state.pack, ROOT / "submissions")
            render_agent_shell(st.session_state.pack, submission_id, path)
else:
    st.info("Start with the example supplier documents, then prepare your answers.")
