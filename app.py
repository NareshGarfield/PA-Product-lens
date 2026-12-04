import pandas as pd
import streamlit as st

from database import get_price_history, init_db
from orchestrator import compare_product

st.set_page_config(page_title="Price Lens — Personal Comparator", layout="wide")
init_db()

st.markdown(
    """
    <style>
        .block-container {
            padding-top: 2.2rem;
            padding-bottom: 2rem;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] {
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            min-height: 220px;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Price Lens")
st.caption("Compare prices, specs, and listings across Amazon.in, Flipkart, and Myntra in one place.")

col1, col2, col3 = st.columns([5.5, 1.5, 1.5], vertical_alignment="bottom")
with col1:
    query = st.text_input(
        "Search product",
        placeholder="e.g., Puma Casual Sneakers, Sony WH-1000XM5",
    )
with col2:
    force_refresh = st.checkbox("Force refresh", value=False)
with col3:
    search_clicked = st.button("Compare", type="primary", use_container_width=True)

if search_clicked and query.strip():
    with st.spinner("Fetching listings from Amazon.in, Flipkart, and Myntra..."):
        result = compare_product(query.strip(), force_refresh=force_refresh)
    st.session_state["last_result"] = result

result = st.session_state.get("last_result")

if result:
    if result.best_deal:
        st.success(
            f"**Lowest Available Option:** {result.best_deal.title} — "
            f"**₹{result.best_deal.selling_price:,.0f}** on `{result.best_deal.store}`"
        )

    st.subheader("Store Results")
    store_cols = st.columns(3, gap="medium")
    store_labels = [
        ("amazon_in", "Amazon.in"),
        ("flipkart", "Flipkart"),
        ("myntra", "Myntra"),
    ]

    for idx, (store_key, store_label) in enumerate(store_labels):
        with store_cols[idx]:
            st.markdown(f"### {store_label}")
            items = result.listings_by_store.get(store_key, [])
            if not items:
                st.info("No listings returned (or blocked/timed out).")
                continue

            for item in items:
                with st.container(border=True):
                    st.markdown(f"**{item.title}**")
                    brand_text = item.brand or "N/A"
                    rating_text = f"{item.rating} / 5" if item.rating else "Not rated"
                    st.caption(f"Brand: {brand_text}  •  Rating: {rating_text}")

                    price_str = f"₹{item.selling_price:,.0f}" if item.selling_price else "Price N/A"
                    mrp_str = (
                        f" | MRP: ₹{item.mrp:,.0f}"
                        if item.mrp and item.mrp != item.selling_price
                        else ""
                    )
                    disc_str = f" ({item.discount_percent}% off)" if item.discount_percent else ""
                    st.markdown(f"**{price_str}**{mrp_str}{disc_str}")

                    if item.highlights:
                        for bullet in item.highlights[:2]:
                            st.caption(f"• {bullet}")

                    st.link_button("View on Store", item.url, use_container_width=True)

                    history = get_price_history(item.store, item.product_id)
                    if len(history) > 1:
                        df_hist = pd.DataFrame(history)
                        st.line_chart(df_hist.set_index("recorded_at")["selling_price"], height=120)

    if result.spec_comparison:
        st.subheader("Specification Comparison (Top Result per Store)")
        spec_df = pd.DataFrame.from_dict(result.spec_comparison, orient="index")
        st.dataframe(spec_df, use_container_width=True)