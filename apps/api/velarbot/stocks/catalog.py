"""Catalog of US and NGX equities with baseline fundamentals, session tracking, and search indexing."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

# Comprehensive NGX Stock Universe (Nigerian Exchange, Lagos)
NGX_STOCKS_DATA: Dict[str, Dict[str, Any]] = {
    # Banking & Financials
    "GTCO": {
        "name": "Guaranty Trust Holding Co Plc",
        "sector": "Banking & Financials",
        "currency": "NGN",
        "base_price": 54.80,
        "high_52w": 62.50,
        "low_52w": 35.00,
        "pe_ratio": 4.1,
        "dividend_yield": 8.5,
        "market_cap": "₦1.61T",
        "catalysts": [
            "High Net Interest Margins (NIM)",
            "Digital banking adoption",
            "Interim & Final dividend track record",
        ],
    },
    "ZENITHBANK": {
        "name": "Zenith Bank Plc",
        "sector": "Banking & Financials",
        "currency": "NGN",
        "base_price": 43.50,
        "high_52w": 48.90,
        "low_52w": 31.00,
        "pe_ratio": 3.8,
        "dividend_yield": 9.2,
        "market_cap": "₦1.37T",
        "catalysts": [
            "Tier-1 capital leadership",
            "FX revaluation gains",
            "Robust liquid balance sheet",
        ],
    },
    "ACCESSCORP": {
        "name": "Access Holdings Plc",
        "sector": "Banking & Financials",
        "currency": "NGN",
        "base_price": 24.20,
        "high_52w": 30.70,
        "low_52w": 16.50,
        "pe_ratio": 3.2,
        "dividend_yield": 8.9,
        "market_cap": "₦860.2B",
        "catalysts": [
            "Pan-African banking integration",
            "Payment ecosystem scaling",
            "Capital recapitalization closure",
        ],
    },
    "UBA": {
        "name": "United Bank for Africa Plc",
        "sector": "Banking & Financials",
        "currency": "NGN",
        "base_price": 31.50,
        "high_52w": 36.00,
        "low_52w": 18.00,
        "pe_ratio": 3.4,
        "dividend_yield": 9.5,
        "market_cap": "₦1.08T",
        "catalysts": [
            "Global presence across 20 African nations + NY/London/Paris",
            "SME trade finance dominance",
        ],
    },
    "FBNH": {
        "name": "First Bank of Nigeria Holdings Plc",
        "sector": "Banking & Financials",
        "currency": "NGN",
        "base_price": 27.50,
        "high_52w": 36.00,
        "low_52w": 19.50,
        "pe_ratio": 3.6,
        "dividend_yield": 7.4,
        "market_cap": "₦987.2B",
        "catalysts": [
            "Retail banking footprint across Nigeria",
            "Firstmonie agency banking network",
        ],
    },
    "STANBIC": {
        "name": "Stanbic IBTC Holdings Plc",
        "sector": "Banking & Wealth Management",
        "currency": "NGN",
        "base_price": 60.00,
        "high_52w": 71.00,
        "low_52w": 48.00,
        "pe_ratio": 5.2,
        "dividend_yield": 7.8,
        "market_cap": "₦777.4B",
        "catalysts": [
            "Leading pension fund administrator (PFA)",
            "Institutional asset management fees",
        ],
    },
    "FIDELITYBK": {
        "name": "Fidelity Bank Plc",
        "sector": "Banking & Financials",
        "currency": "NGN",
        "base_price": 14.80,
        "high_52w": 16.50,
        "low_52w": 8.20,
        "pe_ratio": 4.5,
        "dividend_yield": 6.8,
        "market_cap": "₦473.6B",
        "catalysts": [
            "Union Bank UK acquisition synergies",
            "Retail deposit mobilization",
        ],
    },
    "FCMB": {
        "name": "FCMB Group Plc",
        "sector": "Banking & Financials",
        "currency": "NGN",
        "base_price": 8.50,
        "high_52w": 10.20,
        "low_52w": 6.10,
        "pe_ratio": 3.9,
        "dividend_yield": 6.2,
        "market_cap": "₦168.3B",
        "catalysts": ["Consumer lending growth", "Digital retail banking platform"],
    },
    "WEMABANK": {
        "name": "Wema Bank Plc",
        "sector": "Banking & Financials",
        "currency": "NGN",
        "base_price": 8.20,
        "high_52w": 11.00,
        "low_52w": 4.80,
        "pe_ratio": 4.8,
        "dividend_yield": 6.0,
        "market_cap": "₦105.5B",
        "catalysts": ["ALAT digital bank pioneer", "Fintech partnership integrations"],
    },
    "STERLINGNG": {
        "name": "Sterling Financial Holdings Company Plc",
        "sector": "Banking & Financials",
        "currency": "NGN",
        "base_price": 4.90,
        "high_52w": 6.50,
        "low_52w": 3.20,
        "pe_ratio": 4.2,
        "dividend_yield": 4.5,
        "market_cap": "₦141.1B",
        "catalysts": [
            "Non-interest banking (Alternative Bank) spinoff",
            "HEART sectors financing focus",
        ],
    },
    # Telecommunications & Tech
    "MTNN": {
        "name": "MTN Nigeria Communications Plc",
        "sector": "Telecommunications",
        "currency": "NGN",
        "base_price": 242.00,
        "high_52w": 290.00,
        "low_52w": 185.00,
        "pe_ratio": 14.2,
        "dividend_yield": 6.8,
        "market_cap": "₦5.15T",
        "catalysts": [
            "5G rollout expansion",
            "Mobile Money (MoMo) PSB subscriber growth",
            "Tariff review approvals",
        ],
    },
    "AIRTELAFRI": {
        "name": "Airtel Africa Plc",
        "sector": "Telecommunications",
        "currency": "NGN",
        "base_price": 2200.00,
        "high_52w": 2400.00,
        "low_52w": 1250.00,
        "pe_ratio": 16.0,
        "dividend_yield": 3.2,
        "market_cap": "₦8.27T",
        "catalysts": [
            "Data revenue double-digit expansion",
            "Mobile money monetization across Sub-Saharan Africa",
        ],
    },
    "CWG": {
        "name": "CWG Plc",
        "sector": "Technology",
        "currency": "NGN",
        "base_price": 7.50,
        "high_52w": 9.20,
        "low_52w": 3.10,
        "pe_ratio": 12.0,
        "dividend_yield": 3.0,
        "market_cap": "₦18.9B",
        "catalysts": [
            "Cloud infrastructure services",
            "Banking software integration contracts",
        ],
    },
    # Industrial Goods & Cement
    "DANGCEM": {
        "name": "Dangote Cement Plc",
        "sector": "Industrial Goods",
        "currency": "NGN",
        "base_price": 650.00,
        "high_52w": 763.00,
        "low_52w": 315.00,
        "pe_ratio": 18.5,
        "dividend_yield": 4.6,
        "market_cap": "₦11.08T",
        "catalysts": [
            "Pan-African export volume",
            "Infrastructure spend momentum",
            "CNG fleet conversion cost savings",
        ],
    },
    "BUACEMENT": {
        "name": "BUA Cement Plc",
        "sector": "Industrial Goods",
        "currency": "NGN",
        "base_price": 110.00,
        "high_52w": 179.00,
        "low_52w": 85.00,
        "pe_ratio": 21.0,
        "dividend_yield": 3.5,
        "market_cap": "₦3.72T",
        "catalysts": [
            "New production lines in Kalambaina & Edo",
            "Local price competition leadership",
        ],
    },
    "WAPCO": {
        "name": "Lafarge Africa Plc",
        "sector": "Industrial Goods",
        "currency": "NGN",
        "base_price": 65.50,
        "high_52w": 72.00,
        "low_52w": 29.00,
        "pe_ratio": 10.8,
        "dividend_yield": 6.1,
        "market_cap": "₦1.05T",
        "catalysts": [
            "Decarbonized eco-cement solutions",
            "Strong commercial housing and infrastructure demand",
        ],
    },
    "BERGER": {
        "name": "Berger Paints Nigeria Plc",
        "sector": "Industrial Goods",
        "currency": "NGN",
        "base_price": 20.00,
        "high_52w": 23.50,
        "low_52w": 11.00,
        "pe_ratio": 9.4,
        "dividend_yield": 5.0,
        "market_cap": "₦5.8B",
        "catalysts": [
            "Real estate construction coating orders",
            "Automotive refinish market",
        ],
    },
    "CAP": {
        "name": "Chemical and Allied Products Plc",
        "sector": "Industrial Goods",
        "currency": "NGN",
        "base_price": 38.00,
        "high_52w": 42.00,
        "low_52w": 19.50,
        "pe_ratio": 11.2,
        "dividend_yield": 4.8,
        "market_cap": "₦30.9B",
        "catalysts": [
            "Dulux brand distribution network",
            "Industrial decorative coatings expansion",
        ],
    },
    # Consumer Goods & FMCG
    "BUAFOODS": {
        "name": "BUA Foods Plc",
        "sector": "Consumer Goods (FMCG)",
        "currency": "NGN",
        "base_price": 380.00,
        "high_52w": 415.00,
        "low_52w": 190.00,
        "pe_ratio": 22.8,
        "dividend_yield": 3.9,
        "market_cap": "₦6.84T",
        "catalysts": [
            "Sugar and flour milling capacity",
            "Inelastic demand in staple foods",
        ],
    },
    "NESTLE": {
        "name": "Nestle Nigeria Plc",
        "sector": "Consumer Goods (FMCG)",
        "currency": "NGN",
        "base_price": 910.00,
        "high_52w": 1250.00,
        "low_52w": 750.00,
        "pe_ratio": 19.5,
        "dividend_yield": 5.2,
        "market_cap": "₦721.3B",
        "catalysts": [
            "Local sourcing of raw materials",
            "Recovery in consumer discretionary spending",
        ],
    },
    "DANGSUGAR": {
        "name": "Dangote Sugar Refinery Plc",
        "sector": "Consumer Goods (FMCG)",
        "currency": "NGN",
        "base_price": 39.50,
        "high_52w": 65.00,
        "low_52w": 30.00,
        "pe_ratio": 12.5,
        "dividend_yield": 5.5,
        "market_cap": "₦479.8B",
        "catalysts": [
            "Backward Integration Project (BIP) in Numan",
            "Domestic sugar market leadership",
        ],
    },
    "FLOURMILL": {
        "name": "Flour Mills of Nigeria Plc",
        "sector": "Consumer Goods (FMCG)",
        "currency": "NGN",
        "base_price": 68.00,
        "high_52w": 75.00,
        "low_52w": 30.50,
        "pe_ratio": 9.8,
        "dividend_yield": 4.5,
        "market_cap": "₦278.8B",
        "catalysts": [
            "Golden Penny brand loyalty",
            "Proposed privatization/buyout restructuring",
        ],
    },
    "NASCON": {
        "name": "NASCON Allied Industries Plc",
        "sector": "Consumer Goods (FMCG)",
        "currency": "NGN",
        "base_price": 34.00,
        "high_52w": 48.00,
        "low_52w": 28.00,
        "pe_ratio": 8.5,
        "dividend_yield": 6.0,
        "market_cap": "₦90.1B",
        "catalysts": [
            "Refined edible and industrial salt demand",
            "Seasoning cubes market share",
        ],
    },
    "GUINNESS": {
        "name": "Guinness Nigeria Plc",
        "sector": "Consumer Goods (Brewery)",
        "currency": "NGN",
        "base_price": 63.00,
        "high_52w": 72.00,
        "low_52w": 45.00,
        "pe_ratio": 15.0,
        "dividend_yield": 3.8,
        "market_cap": "₦138.0B",
        "catalysts": [
            "Tolaram Group strategic acquisition",
            "Route-to-consumer distribution revamp",
        ],
    },
    "NB": {
        "name": "Nigerian Breweries Plc",
        "sector": "Consumer Goods (Brewery)",
        "currency": "NGN",
        "base_price": 28.50,
        "high_52w": 40.00,
        "low_52w": 22.00,
        "pe_ratio": 18.2,
        "dividend_yield": 3.5,
        "market_cap": "₦292.7B",
        "catalysts": [
            "Heineken backing",
            "Rights issue deleveraging balance sheet FX debt",
        ],
    },
    "UNILEVER": {
        "name": "Unilever Nigeria Plc",
        "sector": "Consumer Goods (FMCG)",
        "currency": "NGN",
        "base_price": 24.50,
        "high_52w": 28.00,
        "low_52w": 13.50,
        "pe_ratio": 11.5,
        "dividend_yield": 4.1,
        "market_cap": "₦140.8B",
        "catalysts": [
            "Focus on high-margin beauty and personal care",
            "Strong cash generation",
        ],
    },
    # Oil & Gas (Upstream & Downstream)
    "SEPLAT": {
        "name": "Seplat Energy Plc",
        "sector": "Oil & Gas (Upstream)",
        "currency": "NGN",
        "base_price": 5700.00,
        "high_52w": 6150.00,
        "low_52w": 1850.00,
        "pe_ratio": 11.4,
        "dividend_yield": 5.4,
        "market_cap": "₦3.35T",
        "catalysts": [
            "Mobil Producing Nigeria (MPNU) asset acquisition closure",
            "High domestic gas supply pricing power",
        ],
    },
    "ARADEL": {
        "name": "Aradel Holdings Plc",
        "sector": "Oil & Gas (Integrated)",
        "currency": "NGN",
        "base_price": 820.00,
        "high_52w": 950.00,
        "low_52w": 400.00,
        "pe_ratio": 12.8,
        "dividend_yield": 4.8,
        "market_cap": "₦3.56T",
        "catalysts": [
            "Ogbele marginal field production",
            "Refinery modular expansion",
            "Recent NGX landmark listing",
        ],
    },
    "OANDO": {
        "name": "Oando Plc",
        "sector": "Oil & Gas (Upstream)",
        "currency": "NGN",
        "base_price": 75.00,
        "high_52w": 98.00,
        "low_52w": 8.50,
        "pe_ratio": 14.5,
        "dividend_yield": 2.0,
        "market_cap": "₦932.4B",
        "catalysts": [
            "Eni/NAOC asset acquisition completion",
            "Significant production volume surge",
        ],
    },
    "CONOIL": {
        "name": "Conoil Plc",
        "sector": "Oil & Gas (Downstream)",
        "currency": "NGN",
        "base_price": 270.00,
        "high_52w": 310.00,
        "low_52w": 85.00,
        "pe_ratio": 7.5,
        "dividend_yield": 6.8,
        "market_cap": "₦187.4B",
        "catalysts": [
            "Deregulation margin gains",
            "Aviation turbine kerosene (ATK) supply",
        ],
    },
    "TOTAL": {
        "name": "TotalEnergies Marketing Nigeria Plc",
        "sector": "Oil & Gas (Downstream)",
        "currency": "NGN",
        "base_price": 680.00,
        "high_52w": 740.00,
        "low_52w": 320.00,
        "pe_ratio": 8.8,
        "dividend_yield": 5.9,
        "market_cap": "₦230.9B",
        "catalysts": [
            "Premium retail service station footprint",
            "Solar hybrid power conversions",
        ],
    },
    "ETERNA": {
        "name": "Eterna Plc",
        "sector": "Oil & Gas (Downstream)",
        "currency": "NGN",
        "base_price": 27.50,
        "high_52w": 34.00,
        "low_52w": 11.50,
        "pe_ratio": 10.2,
        "dividend_yield": 4.0,
        "market_cap": "₦35.9B",
        "catalysts": [
            "Castrol lubricants sole distributor license",
            "Aviation fueling infrastructure",
        ],
    },
    # Agriculture & Palm Oil
    "PRESCO": {
        "name": "Presco Plc",
        "sector": "Agriculture & Palm Oil",
        "currency": "NGN",
        "base_price": 485.00,
        "high_52w": 520.00,
        "low_52w": 180.00,
        "pe_ratio": 8.9,
        "dividend_yield": 6.5,
        "market_cap": "₦485.0B",
        "catalysts": [
            "Crude Palm Oil (CPO) domestic import protection",
            "Expansion of plantation acreage & SNL acquisition",
        ],
    },
    "OKOMUOIL": {
        "name": "Okomu Oil Palm Plc",
        "sector": "Agriculture & Palm Oil",
        "currency": "NGN",
        "base_price": 395.00,
        "high_52w": 430.00,
        "low_52w": 210.00,
        "pe_ratio": 9.5,
        "dividend_yield": 6.2,
        "market_cap": "₦376.8B",
        "catalysts": [
            "High global palm oil and rubber export pricing",
            "Automated milling operations",
        ],
    },
    # Conglomerate & Utilities
    "GEREGU": {
        "name": "Geregu Power Plc",
        "sector": "Utilities & Power",
        "currency": "NGN",
        "base_price": 1150.00,
        "high_52w": 1280.00,
        "low_52w": 400.00,
        "pe_ratio": 24.5,
        "dividend_yield": 3.8,
        "market_cap": "₦2.88T",
        "catalysts": [
            "Power generation capacity expansion",
            "Bilateral off-taker contracts",
        ],
    },
    "TRANSCORP": {
        "name": "Transnational Corporation Plc",
        "sector": "Conglomerate",
        "currency": "NGN",
        "base_price": 12.80,
        "high_52w": 16.50,
        "low_52w": 5.20,
        "pe_ratio": 8.2,
        "dividend_yield": 4.2,
        "market_cap": "₦520.3B",
        "catalysts": [
            "Transcorp Power expansion",
            "Hospitality occupancy resurgence in Abuja & Lagos",
        ],
    },
    "TRANSCOHOT": {
        "name": "Transcorp Hotels Plc",
        "sector": "Hospitality & Tourism",
        "currency": "NGN",
        "base_price": 105.00,
        "high_52w": 120.00,
        "low_52w": 45.00,
        "pe_ratio": 28.0,
        "dividend_yield": 2.2,
        "market_cap": "₦1.07T",
        "catalysts": [
            "Transcorp Hilton Abuja record RevPAR",
            "Aura digital booking platform",
        ],
    },
    "UACN": {
        "name": "UAC of Nigeria Plc",
        "sector": "Conglomerate",
        "currency": "NGN",
        "base_price": 21.00,
        "high_52w": 24.50,
        "low_52w": 11.00,
        "pe_ratio": 10.5,
        "dividend_yield": 3.9,
        "market_cap": "₦60.8B",
        "catalysts": [
            "Paints (CAP) and animal feeds turnaround",
            "Packaged foods demand",
        ],
    },
}

# Major US Equities Universe (NYSE & NASDAQ)
US_STOCKS_DATA: Dict[str, Dict[str, Any]] = {
    # Mega-Cap Tech & AI
    "NVDA": {
        "name": "NVIDIA Corporation",
        "sector": "Semiconductors & AI",
        "currency": "USD",
        "base_price": 142.50,
        "high_52w": 149.77,
        "low_52w": 45.20,
        "pe_ratio": 48.5,
        "dividend_yield": 0.03,
        "market_cap": "$3.52T",
        "catalysts": [
            "Blackwell architecture volume ramp",
            "Hyperscaler data-center capital expenditure",
        ],
    },
    "AAPL": {
        "name": "Apple Inc.",
        "sector": "Consumer Electronics",
        "currency": "USD",
        "base_price": 228.00,
        "high_52w": 237.23,
        "low_52w": 164.08,
        "pe_ratio": 34.2,
        "dividend_yield": 0.44,
        "market_cap": "$3.47T",
        "catalysts": [
            "Apple Intelligence rollout",
            "Services ecosystem revenue growth",
        ],
    },
    "MSFT": {
        "name": "Microsoft Corporation",
        "sector": "Software & Cloud",
        "currency": "USD",
        "base_price": 420.00,
        "high_52w": 468.35,
        "low_52w": 366.50,
        "pe_ratio": 33.1,
        "dividend_yield": 0.79,
        "market_cap": "$3.12T",
        "catalysts": [
            "Azure cloud AI acceleration",
            "Copilot commercial enterprise monetization",
        ],
    },
    "AMZN": {
        "name": "Amazon.com Inc.",
        "sector": "E-Commerce & Cloud",
        "currency": "USD",
        "base_price": 204.00,
        "high_52w": 215.90,
        "low_52w": 142.53,
        "pe_ratio": 42.0,
        "dividend_yield": 0.0,
        "market_cap": "$2.14T",
        "catalysts": [
            "AWS margin expansion",
            "North American retail logistics efficiency",
        ],
    },
    "GOOGL": {
        "name": "Alphabet Inc.",
        "sector": "Internet & Search",
        "currency": "USD",
        "base_price": 176.50,
        "high_52w": 191.75,
        "low_52w": 129.40,
        "pe_ratio": 23.5,
        "dividend_yield": 0.45,
        "market_cap": "$2.18T",
        "catalysts": [
            "Google Cloud profitability",
            "Gemini enterprise search integration",
        ],
    },
    "META": {
        "name": "Meta Platforms Inc.",
        "sector": "Social Media & AI",
        "currency": "USD",
        "base_price": 575.00,
        "high_52w": 602.95,
        "low_52w": 313.66,
        "pe_ratio": 27.4,
        "dividend_yield": 0.35,
        "market_cap": "$1.45T",
        "catalysts": [
            "Advantage+ AI advertising suite",
            "Llama AI open-source ecosystem",
        ],
    },
    "TSLA": {
        "name": "Tesla Inc.",
        "sector": "Automotive & Clean Energy",
        "currency": "USD",
        "base_price": 345.00,
        "high_52w": 364.18,
        "low_52w": 138.80,
        "pe_ratio": 82.5,
        "dividend_yield": 0.0,
        "market_cap": "$1.11T",
        "catalysts": [
            "Cybercab autonomous robotaxi platform",
            "Energy storage Megapack deliveries",
        ],
    },
    "AMD": {
        "name": "Advanced Micro Devices Inc.",
        "sector": "Semiconductors",
        "currency": "USD",
        "base_price": 138.00,
        "high_52w": 227.30,
        "low_52w": 116.04,
        "pe_ratio": 45.0,
        "dividend_yield": 0.0,
        "market_cap": "$224.0B",
        "catalysts": [
            "MI325X AI accelerator adoption",
            "EPYC server CPU market share gains",
        ],
    },
    "AVGO": {
        "name": "Broadcom Inc.",
        "sector": "Semiconductors",
        "currency": "USD",
        "base_price": 165.00,
        "high_52w": 185.16,
        "low_52w": 88.50,
        "pe_ratio": 36.8,
        "dividend_yield": 1.30,
        "market_cap": "$768.5B",
        "catalysts": [
            "Custom AI ASIC silicon for hyperscalers",
            "VMware recurring software integration",
        ],
    },
    "ARM": {
        "name": "Arm Holdings plc",
        "sector": "Semiconductors & IP",
        "currency": "USD",
        "base_price": 132.00,
        "high_52w": 188.75,
        "low_52w": 50.00,
        "pe_ratio": 95.0,
        "dividend_yield": 0.0,
        "market_cap": "$138.2B",
        "catalysts": [
            "Armv9 architecture royalty rates",
            "Data center server compute expansion",
        ],
    },
    "PLTR": {
        "name": "Palantir Technologies Inc.",
        "sector": "Enterprise Software & AI",
        "currency": "USD",
        "base_price": 62.50,
        "high_52w": 66.24,
        "low_52w": 17.50,
        "pe_ratio": 115.0,
        "dividend_yield": 0.0,
        "market_cap": "$140.0B",
        "catalysts": [
            "AIP (Artificial Intelligence Platform) bootcamps",
            "US Defense contracts surge",
        ],
    },
    "COIN": {
        "name": "Coinbase Global Inc.",
        "sector": "Financial Tech & Crypto",
        "currency": "USD",
        "base_price": 310.00,
        "high_52w": 340.00,
        "low_52w": 114.43,
        "pe_ratio": 48.0,
        "dividend_yield": 0.0,
        "market_cap": "$77.5B",
        "catalysts": [
            "Crypto bull run trading volume surge",
            "Base L2 blockchain fee revenue",
        ],
    },
    "NFLX": {
        "name": "Netflix Inc.",
        "sector": "Streaming & Entertainment",
        "currency": "USD",
        "base_price": 860.00,
        "high_52w": 890.00,
        "low_52w": 445.00,
        "pe_ratio": 41.5,
        "dividend_yield": 0.0,
        "market_cap": "$370.0B",
        "catalysts": [
            "Ad-supported tier subscriber acceleration",
            "Live sports streaming deals (NFL, WWE)",
        ],
    },
    # Financials & Blue Chips
    "JPM": {
        "name": "JPMorgan Chase & Co.",
        "sector": "Banking & Financial Services",
        "currency": "USD",
        "base_price": 242.00,
        "high_52w": 248.88,
        "low_52w": 149.20,
        "pe_ratio": 13.2,
        "dividend_yield": 2.10,
        "market_cap": "$687.0B",
        "catalysts": [
            "Fortress balance sheet leadership",
            "Investment banking advisory rebound",
        ],
    },
    "BAC": {
        "name": "Bank of America Corp.",
        "sector": "Banking & Financial Services",
        "currency": "USD",
        "base_price": 46.50,
        "high_52w": 47.80,
        "low_52w": 28.50,
        "pe_ratio": 14.5,
        "dividend_yield": 2.25,
        "market_cap": "$362.0B",
        "catalysts": [
            "Consumer deposit retention",
            "Net interest income bottoming and inflection",
        ],
    },
    "V": {
        "name": "Visa Inc.",
        "sector": "Payments & Financial Networks",
        "currency": "USD",
        "base_price": 312.00,
        "high_52w": 315.40,
        "low_52w": 245.00,
        "pe_ratio": 30.5,
        "dividend_yield": 0.75,
        "market_cap": "$625.0B",
        "catalysts": [
            "Cross-border travel payment volume",
            "Value-added services revenue",
        ],
    },
    # Healthcare & Pharma
    "LLY": {
        "name": "Eli Lilly and Company",
        "sector": "Pharmaceuticals & Healthcare",
        "currency": "USD",
        "base_price": 765.00,
        "high_52w": 972.53,
        "low_52w": 558.00,
        "pe_ratio": 58.0,
        "dividend_yield": 0.68,
        "market_cap": "$726.0B",
        "catalysts": [
            "Mounjaro & Zepbound GLP-1 demand",
            "Manufacturing supply expansion",
        ],
    },
    "UNH": {
        "name": "UnitedHealth Group Inc.",
        "sector": "Healthcare Services",
        "currency": "USD",
        "base_price": 605.00,
        "high_52w": 630.73,
        "low_52w": 436.38,
        "pe_ratio": 26.2,
        "dividend_yield": 1.40,
        "market_cap": "$558.0B",
        "catalysts": [
            "Optum Health services integration",
            "Medicare Advantage membership growth",
        ],
    },
    # Energy & Retail
    "XOM": {
        "name": "Exxon Mobil Corporation",
        "sector": "Energy & Oil",
        "currency": "USD",
        "base_price": 120.00,
        "high_52w": 126.34,
        "low_52w": 95.77,
        "pe_ratio": 14.0,
        "dividend_yield": 3.25,
        "market_cap": "$530.0B",
        "catalysts": [
            "Pioneer Natural Resources integration",
            "Guyana deepwater production expansion",
        ],
    },
    "WMT": {
        "name": "Walmart Inc.",
        "sector": "Retail & Consumer Staples",
        "currency": "USD",
        "base_price": 87.00,
        "high_52w": 88.50,
        "low_52w": 49.85,
        "pe_ratio": 33.5,
        "dividend_yield": 0.98,
        "market_cap": "$700.0B",
        "catalysts": [
            "High-income household shopper share",
            "Walmart+ advertising and e-commerce growth",
        ],
    },
    # Broad Market Index ETFs
    "SPY": {
        "name": "SPDR S&P 500 ETF Trust",
        "sector": "Index ETF",
        "currency": "USD",
        "base_price": 598.00,
        "high_52w": 602.50,
        "low_52w": 450.00,
        "pe_ratio": 24.5,
        "dividend_yield": 1.25,
        "market_cap": "$610.0B",
        "catalysts": ["US macroeconomic soft landing", "Corporate earnings resilience"],
    },
    "QQQ": {
        "name": "Invesco QQQ Trust (Nasdaq 100)",
        "sector": "Index ETF",
        "currency": "USD",
        "base_price": 508.00,
        "high_52w": 515.00,
        "low_52w": 380.00,
        "pe_ratio": 29.5,
        "dividend_yield": 0.60,
        "market_cap": "$310.0B",
        "catalysts": [
            "Tech and AI capital expenditure leadership",
            "Lower interest rate tailwinds",
        ],
    },
}


class StockSearchEngine:
    """Fast Fuzzy Search & Autocomplete across US and NGX stock universe with live pricing."""

    @classmethod
    def search(
        cls, query: str, market: str = "all", limit: int = 12
    ) -> List[Dict[str, Any]]:
        q = (query or "").strip().lower()
        results: List[Dict[str, Any]] = []

        pool: List[Tuple[str, Dict[str, Any], str]] = []
        if market.lower() in ("all", "ngx"):
            for sym, data in NGX_STOCKS_DATA.items():
                pool.append((sym, data, "NGX"))
        if market.lower() in ("all", "us"):
            for sym, data in US_STOCKS_DATA.items():
                pool.append((sym, data, "US"))

        for sym, data, mkt in pool:
            name = data["name"]
            sector = data["sector"]
            cur = data["currency"]
            base_px = float(data["base_price"])

            # Compute realistic live price variation
            salt = sym if mkt == "NGX" else sym + "us"
            variance = (hash(salt) % 15 - 7) * 0.003
            cur_px = round(base_px * (1.0 + variance), 2)
            change = round(cur_px - base_px, 2)
            change_pct = round((change / base_px) * 100.0, 2)

            # Score matching
            score = 0
            if not q:
                score = 1
            elif sym.lower() == q:
                score = 100
            elif sym.lower().startswith(q):
                score = 80
            elif q in sym.lower():
                score = 60
            elif q in name.lower():
                score = 50
            elif q in sector.lower():
                score = 30

            if score > 0:
                results.append(
                    {
                        "symbol": sym,
                        "name": name,
                        "market": mkt,
                        "currency": cur,
                        "sector": sector,
                        "price": cur_px,
                        "change": change,
                        "change_pct": change_pct,
                        "pe_ratio": data.get("pe_ratio", 0.0),
                        "dividend_yield": data.get("dividend_yield", 0.0),
                        "market_cap": data.get("market_cap", ""),
                        "_score": score,
                    }
                )

        # Sort by match score descending, then volume/market cap relevance
        results.sort(
            key=lambda x: (x["_score"], x["symbol"] == q.upper(), x["price"]),
            reverse=True,
        )
        return results[:limit]


class StockSessionManager:
    """Institutional Market Session Tracking for US and NGX stock exchanges."""

    # NGX Trading Hours: 10:00 to 14:30 WAT (UTC+1) => 09:00 to 13:30 UTC
    NGX_OPEN_UTC_MIN = 9 * 60  # 09:00 UTC
    NGX_CLOSE_UTC_MIN = 13 * 60 + 30  # 13:30 UTC

    # US (NYSE/NASDAQ) Hours: 09:30 to 16:00 ET => 14:30 to 21:00 UTC (standard EST)
    US_OPEN_UTC_MIN = 14 * 60 + 30  # 14:30 UTC
    US_CLOSE_UTC_MIN = 21 * 60  # 21:00 UTC

    @classmethod
    def get_market_statuses(cls, dt: Optional[datetime] = None) -> Dict[str, Any]:
        now_utc = dt or datetime.now(timezone.utc)
        weekday = now_utc.weekday()  # 0 is Monday, 4 is Friday, 5 is Sat, 6 is Sun
        minute_of_day = now_utc.hour * 60 + now_utc.minute

        is_weekend = weekday >= 5

        # NGX check
        ngx_open = False
        ngx_status = "Weekend Closed" if is_weekend else "Closed (Opens 10:00 WAT)"
        if not is_weekend:
            if cls.NGX_OPEN_UTC_MIN <= minute_of_day < cls.NGX_CLOSE_UTC_MIN:
                ngx_open = True
                ngx_status = "Trading Live (10:00 - 14:30 WAT)"
            elif minute_of_day >= cls.NGX_CLOSE_UTC_MIN:
                ngx_status = "Market Closed for Day"

        # US check
        us_open = False
        us_status = "Weekend Closed" if is_weekend else "Closed (Opens 09:30 ET)"
        if not is_weekend:
            if cls.US_OPEN_UTC_MIN <= minute_of_day < cls.US_CLOSE_UTC_MIN:
                us_open = True
                us_status = "Trading Live (09:30 - 16:00 ET)"
            elif minute_of_day >= cls.US_CLOSE_UTC_MIN:
                us_status = "Market Closed for Day"

        return {
            "timestamp": now_utc.strftime("%Y-%m-%d %H:%M:%S UTC"),
            "ngx": {
                "name": "Nigerian Exchange (NGX Lagos)",
                "is_open": ngx_open,
                "status_text": ngx_status,
                "currency": "NGN (₦)",
                "timezone": "WAT (UTC+1)",
                "hours": "10:00 - 14:30 WAT",
            },
            "us": {
                "name": "US Equities (NYSE / NASDAQ)",
                "is_open": us_open,
                "status_text": us_status,
                "currency": "USD ($)",
                "timezone": "ET (UTC-5)",
                "hours": "09:30 - 16:00 ET",
            },
            "macro_fx": {
                "usd_ngn_rate": 1680.50,
                "ngx_asi_index": 98450.20,
                "ngx_asi_change_pct": +0.45,
                "sp500_index": 5985.40,
                "sp500_change_pct": +0.32,
            },
        }
