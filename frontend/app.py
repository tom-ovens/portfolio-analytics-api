import os
from datetime import date, timedelta

import pandas as pd
import requests
import streamlit as st
import json

API_URL = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(page_title="Polymarket Portfolio Analytics", layout="wide")
st.title("Polymarket Portfolio Analytics")


def api_error(response: requests.Response) -> str:
    try:
        detail = response.json().get("detail")
    except ValueError:
        detail = response.text
    return f"Erreur {response.status_code} : {detail}"


def load_portfolios() -> list[dict]:
    response = requests.get(f"{API_URL}/portfolios", timeout=10)
    response.raise_for_status()
    return response.json()

@st.cache_data(ttl=300, show_spinner=False)
def search_markets(query: str) -> list[dict]:
    response = requests.get(
        f"{API_URL}/markets",
        params={"query": query, "limit": 20},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def parse_outcomes(raw) -> list[str]:
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except ValueError:
            return []
    return raw or []


page = st.sidebar.radio("Navigation", ["Backtest", "Créer un portefeuille"])

if page == "Créer un portefeuille":
    st.header("Créer un portefeuille")

    if "positions" not in st.session_state:
        st.session_state.positions = []

    name = st.text_input("Nom du portefeuille")

    st.subheader("1. Chercher un marché")
    query = st.text_input("Mot-clé", placeholder="ex : trump, bitcoin, xi jinping")

    if query:
        try:
            markets = search_markets(query)
        except requests.RequestException as exc:
            st.error(f"Recherche impossible : {type(exc).__name__}")
            markets = []

        if not markets:
            st.warning("Aucun marché trouvé.")
        else:
            market = st.selectbox(
                "Marché", markets, format_func=lambda m: m["question"]
            )
            st.caption(f"Slug : {market['slug']}")

            outcome = st.selectbox("Outcome", parse_outcomes(market.get("outcomes")))

            used = sum(p["weight"] for p in st.session_state.positions)
            weight = st.number_input(
                "Poids",
                min_value=0.01,
                max_value=1.0,
                value=float(max(round(1 - used, 2), 0.01)),
                step=0.05,
            )

            if st.button("Ajouter au portefeuille"):
                st.session_state.positions.append(
                    {
                        "market_slug": market["slug"],
                        "outcome": outcome,
                        "weight": float(weight),
                    }
                )
                st.rerun()

    st.subheader("2. Positions")
    positions = st.session_state.positions

    if positions:
        st.dataframe(pd.DataFrame(positions), use_container_width=True, hide_index=True)
        total_weight = sum(p["weight"] for p in positions)
        st.write(f"Somme des poids : **{total_weight:.2f}**")

        c1, c2 = st.columns(2)
        if c1.button("Retirer la dernière"):
            st.session_state.positions.pop()
            st.rerun()
        if c2.button("Tout vider"):
            st.session_state.positions = []
            st.rerun()

        if st.button("Créer le portefeuille", type="primary"):
            if not name.strip():
                st.error("Le nom est obligatoire.")
            elif abs(total_weight - 1.0) > 1e-6:
                st.error("La somme des poids doit être égale à 1.")
            else:
                response = requests.post(
                    f"{API_URL}/portfolios",
                    json={"name": name.strip(), "positions": positions},
                    timeout=10,
                )
                if response.status_code == 201:
                    st.success(f"Portefeuille créé (id {response.json()['id']}).")
                    st.session_state.positions = []
                else:
                    st.error(api_error(response))
    else:
        st.info("Aucune position pour l'instant.")

    
else:
    st.header("Backtest")

    try:
        portfolios = load_portfolios()
    except requests.RequestException as exc:
        st.error(f"API injoignable : {type(exc).__name__}")
        st.stop()

    if not portfolios:
        st.info("Aucun portefeuille. Crée-en un dans l'onglet « Créer un portefeuille ».")
        st.stop()

    selected = st.selectbox(
        "Portefeuille",
        portfolios,
        format_func=lambda p: f"#{p['id']} - {p['name']}",
    )

    st.subheader("Positions")
    st.dataframe(pd.DataFrame(selected["positions"]), use_container_width=True, hide_index=True)

    col1, col2, col3 = st.columns(3)
    start = col1.date_input("Début", date.today() - timedelta(days=365))
    end = col2.date_input("Fin", date.today())
    rf = col3.number_input("Taux sans risque", min_value=0.0, max_value=1.0, value=0.0, step=0.01)

    if st.button("Lancer le backtest", type="primary"):
        with st.spinner("Récupération des prix Polymarket..."):
            try:
                response = requests.post(
                    f"{API_URL}/portfolios/{selected['id']}/backtests",
                    json={
                        "start_date": start.isoformat(),
                        "end_date": end.isoformat(),
                        "risk_free_rate": rf,
                    },
                    timeout=120,
                )
            except requests.RequestException as exc:
                st.error(f"API injoignable : {type(exc).__name__}")
                st.stop()

        if response.status_code != 200:
            st.error(api_error(response))
        else:
            data = response.json()
            m1, m2, m3 = st.columns(3)
            m1.metric("Rendement total", f"{data['total_return']:.2%}")
            m2.metric("Rendement annualisé", f"{data['annualized_return']:.2%}")
            m3.metric("Volatilité annualisée", f"{data['annualized_volatility']:.2%}")

            m4, m5 = st.columns(2)
            sharpe = data.get("sharpe_ratio")
            m4.metric("Ratio de Sharpe", "n/a" if sharpe is None else f"{sharpe:.2f}")
            m5.metric("Drawdown maximal", f"{data['max_drawdown']:.2%}")
            curve = pd.DataFrame(data["portfolio_value"])
            curve["date"] = pd.to_datetime(curve["date"])
            curve = curve.set_index("date")
            curve["PnL (%)"] = (curve["value"] - 1) * 100

            st.subheader("Courbe de PnL")
            st.line_chart(curve["PnL (%)"])