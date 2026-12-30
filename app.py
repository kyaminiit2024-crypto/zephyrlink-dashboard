"""Zephyrlink Fibre dashboard: starter app for Workora Data Analytics, Task 5.

Start it on your computer:
    pip install -r requirements.txt
    streamlit run app.py

The data is made up for practice. The four KPI cards, the three filters and one chart are done.
Completed by Yamini.
"""
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA = Path(__file__).parent / 'data'
st.set_page_config(page_title='Zephyrlink Fibre dashboard', layout='wide')


def inr(value):
    """Indian digit grouping: 6954510 -> 69,54,510."""
    whole = f'{value:.0f}'
    head, tail = whole[:-3], whole[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    return ','.join(([head] if head else []) + parts + [tail])


@st.cache_data
def load():
    bills = pd.read_csv(DATA / 'monthly_bills.csv')
    customers = pd.read_csv(DATA / 'customers.csv', parse_dates=['SignupDate', 'ChurnDate'])
    plans = pd.read_csv(DATA / 'plans.csv')
    cities = pd.read_csv(DATA / 'cities.csv')
    customers = customers.merge(cities[['City', 'Region']], on='City', how='left')
    bills = (bills.merge(customers[['CustomerID', 'City', 'Region', 'PaymentMethod', 'ChurnDate']],
                         on='CustomerID', how='left')
                  .merge(plans[['PlanID', 'PlanCategory']], on='PlanID', how='left'))
    bills['LeftThisMonth'] = bills['ChurnDate'].dt.strftime('%Y-%m') == bills['BillMonth']
    return bills


def month_label(month):
    return pd.Timestamp(month + '-01').strftime('%b %Y')


bills = load()
months = sorted(bills['BillMonth'].unique().tolist())

st.markdown(
    "<div style='background:linear-gradient(90deg,#1a1446,#4b3f9e);padding:20px 24px;border-radius:14px;color:white'>"
    "<div style='font-size:28px;font-weight:700'>📡 Zephyrlink Fibre: revenue and churn</div>"
    "<div>Workora Data Analytics Task 5 · Yamini · made-up practice data</div></div>",
    unsafe_allow_html=True)
st.write('')

# ---- filters -------------------------------------------------------------------------------
f1, f2, f3 = st.columns([2, 1, 1])
start, end = f1.select_slider('Months', options=months, value=(months[0], months[-1]), format_func=month_label)
regions = f2.multiselect('Region', sorted(bills['Region'].unique().tolist()), placeholder='All regions')
categories = f3.multiselect('Plan category', ['Basic', 'Standard', 'Premium', 'Ultra'], placeholder='All categories')

view = bills[(bills['BillMonth'] >= start) & (bills['BillMonth'] <= end)]
if regions:
    view = view[view['Region'].isin(regions)]
if categories:
    view = view[view['PlanCategory'].isin(categories)]
if view.empty:
    st.warning('No bills match these filters. Clear a filter to see data.')
    st.stop()

# ---- KPI cards -----------------------------------------------------------------------------
revenue = view['AmountINR'].sum()
active = view.loc[view['BillMonth'] == end, 'CustomerID'].nunique()
churn = view.loc[view['LeftThisMonth'], 'CustomerID'].nunique() / view['CustomerID'].nunique() * 100
ticket = revenue / len(view)

k1, k2, k3, k4 = st.columns(4)
k1.metric('Total revenue', f'₹{inr(revenue)}', border=True)
k2.metric(f'Active users ({month_label(end)})', inr(active), border=True)
k3.metric('Churn %', f'{churn:.2f}%', border=True)
k4.metric('Avg ticket size', f'₹{ticket:,.2f}', border=True)
st.caption('Churn % = customers who left in the selected months ÷ customers billed in them. '
           'Avg ticket size = revenue ÷ number of bills.')

# ---- charts --------------------------------------------------------------------------------
BLUE, ORANGE = '#4b3f9e', '#e07a1f'   # purple-blue = revenue, orange = churn


def churn_by(column):
    billed = view.groupby(column)['CustomerID'].nunique()
    left = view[view['LeftThisMonth']].groupby(column)['CustomerID'].nunique()
    table = pd.DataFrame({'Billed': billed, 'Left': left.reindex(billed.index, fill_value=0)})
    table['Churn %'] = (table['Left'] / table['Billed'] * 100).round(2)
    return table.reset_index()


def bar(table, category, value, colour, fmt):
    base = alt.Chart(table).encode(
        y=alt.Y(f'{category}:N', sort='-x', title=None),
        x=alt.X(f'{value}:Q', title=value, scale=alt.Scale(zero=True)),
        tooltip=list(table.columns))
    return base.mark_bar(color=colour, cornerRadiusEnd=4) + base.mark_text(
        align='left', dx=4, color='gray').encode(text=alt.Text(f'{value}:Q', format=fmt))


monthly = view.groupby('BillMonth', as_index=False)['AmountINR'].sum()
monthly['Month'] = pd.to_datetime(monthly['BillMonth'] + '-01')
monthly['Revenue (₹)'] = monthly['AmountINR']
st.subheader('📈 Revenue by month (₹)')
st.altair_chart(
    alt.Chart(monthly).mark_area(color=BLUE, opacity=0.35, line={'color': BLUE}, point=True).encode(
        x=alt.X('yearmonth(Month):T', title='Month'),
        y=alt.Y('Revenue (₹):Q', scale=alt.Scale(zero=True)),
        tooltip=[alt.Tooltip('yearmonth(Month):T', title='Month'), alt.Tooltip('Revenue (₹):Q', format=',')]),
    use_container_width=True)

by_region = view.groupby('Region', as_index=False)['AmountINR'].sum().rename(columns={'AmountINR': 'Revenue (₹)'})
by_category = churn_by('PlanCategory')
by_payment = churn_by('PaymentMethod')

c1, c2 = st.columns(2)   # side by side on a laptop, stacked on a phone
c1.subheader('🗺️ Revenue by region (₹)')
c1.altair_chart(bar(by_region, 'Region', 'Revenue (₹)', BLUE, ','), use_container_width=True)
c2.subheader('📉 Churn % by plan category')
c2.altair_chart(bar(by_category, 'PlanCategory', 'Churn %', ORANGE, '.2f'), use_container_width=True)

st.subheader('💳 Churn % by payment method')
st.altair_chart(bar(by_payment, 'PaymentMethod', 'Churn %', ORANGE, '.2f'), use_container_width=True)

# ---- insight that follows the filters ------------------------------------------------------
top_region = by_region.loc[by_region['Revenue (₹)'].idxmax(), 'Region']
worst = by_payment.loc[by_payment['Churn %'].idxmax()]
st.info(f"💡 For these filters, **{top_region}** bills the most. "
        f"**{worst['PaymentMethod']}** customers have the highest churn ({worst['Churn %']:.2f}%).")
