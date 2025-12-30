


# crypto_app/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.db import connection
from django.urls import reverse
from django.contrib.auth import get_user_model
# from django.contrib.auth.decorators import login_required

from .models import (
    Asset, Exchange, Resolution, MarketType, Category, Unit,
    Result,
    BacktestRun, BacktestMetricSelection,
)

User = get_user_model()

# -------------------------------------------------------------------
# Helper: list of data sources (schema + display name)
# -------------------------------------------------------------------

SOURCES = [
    {"key": "binance", "name": "Binance"},
    {"key": "glassnode", "name": "Glassnode"},
    {"key": "coinglass", "name": "Coinglass"},
    {"key": "defillama", "name": "Defillama"},
    {"key": "fred", "name": "FRED"},
    {"key": "hyblock", "name": "Hyblock"},
    # add/remove as needed
]


def _get_schema_from_source_key(source_key: str) -> str:
    """Map UI source key -> schema name (same string for now)."""
    return source_key


# -------------------------------------------------------------------
# HOME
# -------------------------------------------------------------------
'''
# @login_required
def home(request):
    """Home page – show "Source" + metric count per source (from <schema>.metric)."""
    source_summary = []
    with connection.cursor() as cur:
        for src in SOURCES:
            schema = _get_schema_from_source_key(src["key"])
            try:
                cur.execute(f'SELECT COUNT(*) FROM "{schema}"."metric";')
                count = cur.fetchone()[0]
            except Exception:
                # If schema/table doesn't exist yet, treat as 0
                count = 0

            source_summary.append({
                "source_id": src["key"],
                "source_name": src["name"],
                "metric_count": count,
            })

    return render(request, "home.html", {"source_summary": source_summary})
'''

def home(request):
    """
    Home page summary:
    1. Source summary       (from each <schema>.metric)
    2. Coin summary         (from public.asset + provider.metric.asset_id)
    3. Resolution summary   (from public.resolution + provider.metric.resolution_id)
    4. Exchange summary     (from public.exchange + provider.metric.exchange_id)
    """
    source_summary = []
    coin_summary = []
    resolution_summary = []
    exchange_summary = []

    # ===========================
    # 1. SOURCE SUMMARY
    # ===========================
    with connection.cursor() as cur:
        for src in SOURCES:
            schema = src["key"]
            try:
                cur.execute(f'SELECT COUNT(*) FROM "{schema}"."metric";')
                count = cur.fetchone()[0]
            except Exception:
                count = 0

            source_summary.append({
                "source_id": schema,
                "source_name": src["name"],
                "metric_count": count,
            })

    # ===========================
    # 2. COIN SUMMARY
    # ===========================
    assets = Asset.objects.all()
    for asset in assets:
        total = 0
        with connection.cursor() as cur:
            for src in SOURCES:
                schema = src["key"]
                try:
                    cur.execute(
                        f'SELECT COUNT(*) FROM "{schema}"."metric" WHERE asset_id = %s;',
                        [asset.id]
                    )
                    total += cur.fetchone()[0]
                except Exception:
                    continue

        coin_summary.append({
            "coin_name": asset.symbol,
            "metric_count": total,
        })

    # ===========================
    # 3. RESOLUTION SUMMARY
    # ===========================
    resolutions = Resolution.objects.all()
    for res in resolutions:
        total = 0
        with connection.cursor() as cur:
            for src in SOURCES:
                schema = src["key"]
                try:
                    cur.execute(
                        f'SELECT COUNT(*) FROM "{schema}"."metric" WHERE resolution_id = %s;',
                        [res.id]
                    )
                    total += cur.fetchone()[0]
                except:
                    continue

        resolution_summary.append({
            "resolution_name": res.resolution,
            "metric_count": total,
        })

        

    # ===========================
    # 4. EXCHANGE SUMMARY
    # ===========================
    exchanges = Exchange.objects.all()
    for ex in exchanges:
        total = 0
        with connection.cursor() as cur:
            for src in SOURCES:
                schema = src["key"]
                try:
                    cur.execute(
                        f'SELECT COUNT(*) FROM "{schema}"."metric" WHERE exchange_id = %s;',
                        [ex.id]
                    )
                    total += cur.fetchone()[0]
                except:
                    continue

        exchange_summary.append({
            "exchange_name": ex.name,
            "metric_count": total,
        })

    return render(request, "home.html", {
        "source_summary": source_summary,
        "coin_summary": coin_summary,
        "resolution_summary": resolution_summary,
        "exchange_summary": exchange_summary,
    })



SOURCE_TO_SCHEMA = {
    "Binance": "binance",
    "Glassnode": "glassnode",
    "Coinglass": "coinglass",
    "Defillama": "defillama",
    "FRED": "fred",
    "Hyblock": "hyblock",
    "Santiment": "santiment",
}

# ----------------------------
# Helper
# ----------------------------
def column_exists(schema, table, column):
    with connection.cursor() as cur:
        cur.execute("""
            SELECT EXISTS (
                SELECT 1
                FROM information_schema.columns
                WHERE table_schema = %s
                  AND table_name = %s
                  AND column_name = %s
            );
        """, [schema, table, column])
        return cur.fetchone()[0]


# ----------------------------
# Main View (GROUPED)
# ----------------------------
def metric_parameter_list(request):
    selected_source_key = request.GET.get("source", "ALL")
    search = (request.GET.get("q") or "").strip()

    metric_parameters = []

    with connection.cursor() as cur:

        union_queries = []
        params = []

        schemas = (
            SOURCE_TO_SCHEMA.items()
            if selected_source_key == "ALL"
            else [(selected_source_key, SOURCE_TO_SCHEMA[selected_source_key])]
        )

        for source_name, schema in schemas:

            col_market = (
                "market_type_id" if column_exists(schema, "metric", "market_type_id")
                else "market_type" if column_exists(schema, "metric", "market_type")
                else None
            )

            col_exchange = (
                "exchange_id" if column_exists(schema, "metric", "exchange_id")
                else "exchange" if column_exists(schema, "metric", "exchange")
                else None
            )

            col_addition = (
                "addition" if column_exists(schema, "metric", "addition")
                else "range" if column_exists(schema, "metric", "range")
                else None
            )

            q = f"""
                SELECT
                    m.metric                              AS metric_name,
                    STRING_AGG(DISTINCT a.name, ', ')     AS coin,
                    STRING_AGG(DISTINCT r.resolution, ', ') AS resolution,
                    STRING_AGG(DISTINCT mt.name, ', ')    AS market_type,
                    STRING_AGG(DISTINCT u.name, ', ')     AS unit,
                    STRING_AGG(DISTINCT e.exchange_name, ', ') AS exchange,
                    %s                                   AS source,
                    STRING_AGG(DISTINCT COALESCE(m.{col_addition}, '0'), ', ') AS addition
                FROM {schema}.metric m
                LEFT JOIN public.asset a ON a.asset_id = m.asset_id
                LEFT JOIN public.resolution r ON r.resolution_id = m.resolution_id
                LEFT JOIN public.market_type mt ON mt.market_type_id = m.{col_market}
                LEFT JOIN public.unit u ON u.unit_id = m.unit
                LEFT JOIN public.exchange e ON e.exchange_id = m.{col_exchange}
                WHERE m.metric IS NOT NULL
                  AND m.metric <> ''
                  AND (%s = '' OR m.metric ILIKE %s)
                GROUP BY m.metric
            """

            union_queries.append(q)
            params += [source_name, search, f"%{search}%"]

        final_sql = " UNION ALL ".join(union_queries) + " ORDER BY metric_name;"
        cur.execute(final_sql, params)

        rows = cur.fetchall()

    for row in rows:
        metric_name, coin, resolution, market_type, unit, exchange, source, addition = row

        metric_parameters.append({
            "metric": metric_name,
            "coin": coin or "None",
            "resolution": resolution or "None",
            "market_type": market_type or "None",
            "unit": unit or "None",
            "exchange": exchange or "None",
            "source": source,
            "addition": addition or "0",
        })

    sources_ctx = (
        [{"id": "ALL", "name": "ALL", "selected": selected_source_key == "ALL"}] +
        [{"id": k, "name": k, "selected": k == selected_source_key} for k in SOURCE_TO_SCHEMA]
    )

    return render(request, "metric_parameter_list.html", {
        "metric_parameters": metric_parameters,
        "sources": sources_ctx,
        "selected_source": selected_source_key,
        "search": search,
    })



def view_metric(request, metric_name):

    union_queries = []
    params = []

    for schema in SOURCE_TO_SCHEMA.values():

        q = f"""
            SELECT 
                m.metric_id,
                m.metric AS metric_name,
                a.name AS coin,
                r.resolution,
                mt.name AS market_type,
                u.name AS unit,
                s.source_name,
                e.exchange_name,
                m.range AS addition,

                MIN(d.ts) AS start_date,
                MAX(d.ts) AS end_date

            FROM {schema}.metric m

            LEFT JOIN {schema}.crypto_data d
                   ON d.metric_id = m.metric_id

            LEFT JOIN public.asset a        ON m.asset_id = a.asset_id
            LEFT JOIN public.resolution r   ON m.resolution_id = r.resolution_id
            LEFT JOIN public.market_type mt ON mt.market_type_id = m.market_type
            LEFT JOIN public.unit u         ON u.unit_id = m.unit
            LEFT JOIN public.source s       ON s.source_id = m.source_id
            LEFT JOIN public.exchange e     ON e.exchange_id = m.exchange_id

            WHERE m.metric = %s
            GROUP BY
                m.metric_id,
                m.metric,
                a.name,
                r.resolution,
                mt.name,
                u.name,
                s.source_name,
                e.exchange_name,
                m.range
        """

        union_queries.append(q)
        params.append(metric_name)

    final_sql = " UNION ALL ".join(union_queries) + " ORDER BY coin, resolution;"

    with connection.cursor() as cur:
        cur.execute(final_sql, params)
        rows = cur.fetchall()

    results = []
    for row in rows:
        (
            metric_id,
            metric,
            coin,
            resolution,
            market_type,
            unit,
            source_name,
            exchange_name,
            addition,
            start_date,
            end_date,
        ) = row

        results.append({
            "metric_id": metric_id,
            "metric": metric,
            "coin": coin or "None",
            "resolution": resolution or "None",
            "market_type": market_type or "None",
            "unit": unit or "None",
            "source": source_name or "None",
            "exchange": exchange_name or "None",
            "addition": addition or "0",
            "start_date": start_date,
            "end_date": end_date,
        })

    return render(request, "view_metric.html", {
        "metric_name": metric_name,
        "rows": results,
    })

def metric_list(request):

    # 1. Read incoming filters
    selected_source_key = request.GET.get("source", "Binance")
    search = (request.GET.get("q") or "").strip()

    exchange_id = request.GET.get("exchange_id")
    asset_id = request.GET.get("asset_id")
    resolution_id = request.GET.get("resolution_id")
    market_type_id = request.GET.get("market_type_id")
    category_id = request.GET.get("category_id")
    unit_id = request.GET.get("unit_id")
    is_multidim = request.GET.get("is_multidim")

    # 1B. SAFE SCHEMA LOOKUP (IMPORTANT FIX)
    schema = SOURCE_TO_SCHEMA.get(selected_source_key)

    if schema is None:
        # fallback to Binance to avoid crash
        selected_source_key = "Binance"
        schema = SOURCE_TO_SCHEMA["Binance"]

    # 2. Build WHERE SQL
    where = ["(%s = '' OR m.metric ILIKE %s)"]
    params = [search, f"%{search}%"]

    if exchange_id:
        where.append("m.exchange_id = %s")
        params.append(exchange_id)

    if asset_id:
        where.append("m.asset_id = %s")
        params.append(asset_id)

    if resolution_id:
        where.append("m.resolution_id = %s")
        params.append(resolution_id)

    if market_type_id:
        where.append("m.market_type = %s")
        params.append(market_type_id)

    if category_id:
        where.append("m.category_id = %s")
        params.append(category_id)

    if unit_id:
        where.append("m.unit = %s")
        params.append(unit_id)

    if is_multidim in ["true", "false"]:
        where.append("m.is_multidim = %s")
        params.append(is_multidim == "true")

    where_sql = " AND ".join(where)

    # 3. Full SQL with start/end dates
    sql = f"""
        SELECT 
            m.metric_id,
            m.metric,
            a.name AS coin,
            e.exchange_name,
            r.resolution,
            mt.name AS market_type,
            c.category_name,
            u.name AS unit,
            m.range,
            s.source_name,
            m.is_multidim,
            MIN(cd.ts) AS start_date,
            MAX(cd.ts) AS end_date
        FROM {schema}.metric m
        LEFT JOIN public.asset a ON m.asset_id = a.asset_id
        LEFT JOIN public.exchange e ON m.exchange_id = e.exchange_id
        LEFT JOIN public.resolution r ON m.resolution_id = r.resolution_id
        LEFT JOIN public.market_type mt ON m.market_type = mt.market_type_id
        LEFT JOIN public.category c ON m.category_id = c.category_id
        LEFT JOIN public.unit u ON m.unit = u.unit_id
        LEFT JOIN public.source s ON m.source_id = s.source_id
        LEFT JOIN {schema}.crypto_data cd ON cd.metric_id = m.metric_id
        WHERE {where_sql}
        GROUP BY 
            m.metric_id, m.metric, a.name, e.exchange_name,
            r.resolution, mt.name, c.category_name, u.name,
            m.range, s.source_name, m.is_multidim
        ORDER BY m.metric;
    """

    # 4. Execute SQL
    metrics = []
    with connection.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()

    # 5. Build result list
    for (
        metric_id, metric_name, coin, exchange, resolution,
        market_type, category, unit, addition, source_name,
        is_multidim, start_date, end_date
    ) in rows:

        metrics.append({
            "id": metric_id,
            "metric": metric_name,
            "coin": coin,
            "exchange": exchange,
            "resolution": resolution,
            "market_type": market_type,
            "category": category,
            "unit": unit,
            "addition": addition,
            "source": source_name,
            "is_multidim": is_multidim,
            "start_date": start_date,
            "end_date": end_date,
        })

    # 6. Build source dropdown
    sources = [
        {"id": k, "name": k, "selected": k == selected_source_key}
        for k in SOURCE_TO_SCHEMA.keys()
    ]

    return render(request, "metric_list.html", {
        "metrics": metrics,
        "sources": sources,
        "selected_source": selected_source_key,
        "filters": {
            "q": search,
            "asset_id": asset_id,
            "exchange_id": exchange_id,
            "resolution_id": resolution_id,
            "market_type_id": market_type_id,
            "category_id": category_id,
            "unit_id": unit_id,
            "is_multidim": is_multidim,
        }
    })

# -------------------------------------------------------------------
# METRIC EDIT  (FINAL – schema-safe, ORM-safe)
# -------------------------------------------------------------------
# @login_required
def metric_edit(request, metric_id):
    selected_source_key = request.GET.get("source", SOURCES[0]["key"])
    schema = _get_schema_from_source_key(selected_source_key)

    # ------------------------------------------------------------
    # LOAD METRIC (CORRECT SCHEMA + CORRECT COLUMNS)
    # ------------------------------------------------------------
    with connection.cursor() as cur:
        cur.execute(
            f"""
            SELECT
                m.metric_id,
                m.metric,

                m.asset_id,
                a.symbol                  AS asset_symbol,

                m.exchange_id,
                e.exchange_name           AS exchange_name,

                m.resolution_id,
                r.resolution              AS resolution_name,

                m.market_type,
                mt.name                   AS market_type_name,

                m.unit,
                u.name                    AS unit_name,

                m.range
            FROM "{schema}".metric m
            LEFT JOIN public.asset a
                   ON a.asset_id = m.asset_id
            LEFT JOIN public.exchange e
                   ON e.exchange_id = m.exchange_id
            LEFT JOIN public.resolution r
                   ON r.resolution_id = m.resolution_id
            LEFT JOIN public.market_type mt
                   ON mt.market_type_id = m.market_type
            LEFT JOIN public.unit u
                   ON u.unit_id = m.unit
            WHERE m.metric_id = %s
            """,
            [metric_id],
        )
        row = cur.fetchone()

    if not row:
        return render(
            request,
            "metric_edit.html",
            {"error": "Metric not found"},
            status=404,
        )

    (
        metric_id,
        metric_name,
        asset_id,
        asset_symbol,
        exchange_id,
        exchange_name,
        resolution_id,
        resolution_name,
        market_type_id,
        market_type_name,
        unit_id,
        unit_name,
        addition,
    ) = row

    # ------------------------------------------------------------
    # HANDLE SAVE (UPDATE metric table ONLY)
    # ------------------------------------------------------------
    if request.method == "POST":
        new_metric_name = request.POST.get("metric", metric_name)

        with connection.cursor() as cur:
            cur.execute(
                f"""
                UPDATE "{schema}".metric
                SET metric = %s
                WHERE metric_id = %s
                """,
                [new_metric_name, metric_id],
            )

        return redirect(
            reverse("metric_edit", args=[metric_id])
            + f"?source={selected_source_key}"
        )

    # ------------------------------------------------------------
    # LOAD PREVIEW DATA (crypto_data)
    # ------------------------------------------------------------
    with connection.cursor() as cur:
        cur.execute(
            f"""
            SELECT ts, value
            FROM "{schema}".crypto_data
            WHERE metric_id = %s
            ORDER BY ts DESC
            LIMIT 200
            """,
            [metric_id],
        )
        data_rows = cur.fetchall()

    # ------------------------------------------------------------
    # CONTEXT — SAFE & TEMPLATE-FRIENDLY
    # ------------------------------------------------------------
    context = {
        "metric": {
            "metric_id": metric_id,
            "metric": metric_name,
            "coin": asset_symbol,
            "exchange": exchange_name,
            "resolution": resolution_name,
            "market_type": market_type_name,
            "unit": unit_name,
            "source": selected_source_key.upper(),
            "addition": addition,
        },
        "data_rows": [
            {
                "ts": ts,
                "value": value,
            }
            for (ts, value) in data_rows
        ],
    }

    return render(request, "metric_edit.html", context)


def metric_select(request):
    return render(request, "metric_select.html", {
        "debug": "metric_select_view_reached"
    })


# @login_required
def backtest_list(request):
    """Select Backtest page – list all backtest runs with filters."""
    user_id = request.GET.get("user_id")
    q = (request.GET.get("q") or "").strip()

    qs = BacktestRun.objects.select_related("user").all()

    if user_id:
        qs = qs.filter(user_id=user_id)
    if q:
        qs = qs.filter(name__icontains=q)

    backtests = [
        {
            "id": bt.id,
            "name": bt.name,
            "user": {"username": bt.user.username},
            "created_at": bt.created_at,
        }
        for bt in qs.order_by("-created_at")
    ]

    users = [
        {"id": u.id, "username": u.username}
        for u in User.objects.all().order_by("username")
    ]

    context = {
        "backtests": backtests,
        "users": users,
        "selected_user_id": user_id,
        "search": q,
    }
    return render(request, "backtest_list.html", context)
