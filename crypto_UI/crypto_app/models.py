# models.py
from django.conf import settings
from django.db import models


# ==========================
# PUBLIC SCHEMA
# ==========================

class Asset(models.Model):
    """Canonical asset (BTC, ETH, etc.)."""
    id = models.AutoField(primary_key=True, db_column="asset_id")
    symbol = models.CharField(max_length=50)
    name = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        db_table = '"public"."asset"'
        managed = False

    def __str__(self):
        return self.symbol


class Exchange(models.Model):
    id = models.AutoField(primary_key=True, db_column="exchange_id")
    name = models.CharField(max_length=100, db_column="exchange_name")

    class Meta:
        db_table = '"public"."exchange"'
        managed = False

    def __str__(self):
        return self.name


class Resolution(models.Model):
    id = models.AutoField(primary_key=True, db_column="resolution_id")
    resolution = models.CharField(max_length=100)  
    expected_row_per_day = models.IntegerField(null=True)
    duration_seconds = models.IntegerField(null=True)

    class Meta:
        db_table = '"public"."resolution"'
        managed = False

    def __str__(self):
        return self.resolution


class Source(models.Model):
    id = models.AutoField(primary_key=True, db_column="source_id")
    name = models.CharField(max_length=100, db_column="source_name")
    base_url = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        db_table = '"public"."source"'
        managed = False

    def __str__(self):
        return self.name


class MarketType(models.Model):
    id = models.AutoField(primary_key=True, db_column="market_type_id")
    name = models.CharField(max_length=50, db_column="market_type_name")

    class Meta:
        db_table = '"public"."market_type"'
        managed = False

    def __str__(self):
        return self.name


class Category(models.Model):
    id = models.AutoField(primary_key=True, db_column="category_id")
    name = models.CharField(max_length=100, db_column="category_name")

    class Meta:
        db_table = '"public"."category"'
        managed = False

    def __str__(self):
        return self.name


class Unit(models.Model):
    id = models.AutoField(primary_key=True, db_column="unit_id")
    name = models.CharField(max_length=50, db_column="unit_name")

    class Meta:
        db_table = '"public"."unit"'
        managed = False

    def __str__(self):
        return self.name


# ==========================
# PROVIDER: BINANCE
# ==========================

class BinanceMetric(models.Model):
    """Dictionary row describing a single Binance metric."""
    id = models.AutoField(primary_key=True, db_column="metric_id")
    metric = models.CharField(max_length=255)

    asset = models.ForeignKey(Asset, db_column="asset_id",
                              on_delete=models.DO_NOTHING, null=True, blank=True)
    exchange = models.ForeignKey(Exchange, db_column="exchange_id",
                                on_delete=models.DO_NOTHING, null=True, blank=True)
    resolution = models.ForeignKey(Resolution, db_column="resolution_id",
                                   on_delete=models.DO_NOTHING, null=True, blank=True)
    market_type = models.ForeignKey(MarketType, db_column="market_type_id",
                                    on_delete=models.DO_NOTHING, null=True, blank=True)
    category = models.ForeignKey(Category, db_column="category_id",
                                 on_delete=models.DO_NOTHING, null=True, blank=True)
    unit = models.ForeignKey(Unit, db_column="unit_id",
                             on_delete=models.DO_NOTHING, null=True, blank=True)

    class Meta:
        db_table = '"binance"."metric"'
        managed = False

    def __str__(self):
        return self.metric


class BinanceCryptoData(models.Model):
    id = models.BigAutoField(primary_key=True)
    metric = models.ForeignKey(BinanceMetric, db_column="metric_id",
                               on_delete=models.DO_NOTHING)
    time = models.DateTimeField()
    value = models.FloatField()

    class Meta:
        db_table = '"binance"."crypto_data"'
        managed = False
        indexes = [
            models.Index(fields=["metric", "time"]),
        ]


# ==========================
# BACKTEST SCHEMA
# ==========================

class Mode(models.Model):
    id = models.AutoField(primary_key=True, db_column="mode_id")
    mode = models.CharField(max_length=50)

    class Meta:
        db_table = '"backtest"."mode"'
        managed = False

    def __str__(self):
        return self.mode


class Direction(models.Model):
    id = models.AutoField(primary_key=True, db_column="direction_id")
    direction = models.CharField(max_length=20)

    class Meta:
        db_table = '"backtest"."direction"'
        managed = False

    def __str__(self):
        return self.direction


class BacktestResolution(models.Model):
    id = models.AutoField(primary_key=True, db_column="resolution_id")
    resolution_pd = models.CharField(max_length=50)

    class Meta:
        db_table = '"backtest"."resolution"'
        managed = False

    def __str__(self):
        return self.resolution_pd


class BacktestAsset(models.Model):
    id = models.AutoField(primary_key=True, db_column="asset_id")
    asset = models.CharField(max_length=50)

    class Meta:
        db_table = '"backtest"."asset"'
        managed = False

    def __str__(self):
        return self.asset


class Strategy(models.Model):
    id = models.AutoField(primary_key=True, db_column="strategy_id")
    strategy = models.CharField(max_length=100)

    class Meta:
        db_table = '"backtest"."strategy"'
        managed = False

    def __str__(self):
        return self.strategy


class Result(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255)

    mode = models.ForeignKey(Mode, db_column="mode_id", on_delete=models.DO_NOTHING)
    direction = models.ForeignKey(Direction, db_column="direction_id", on_delete=models.DO_NOTHING)
    resolution = models.ForeignKey(BacktestResolution, db_column="resolution_id", on_delete=models.DO_NOTHING)
    asset = models.ForeignKey(BacktestAsset, db_column="asset_id", on_delete=models.DO_NOTHING)
    strategy = models.ForeignKey(Strategy, db_column="strategy_id", on_delete=models.DO_NOTHING)

    sharpe = models.FloatField()
    pf_blob = models.BinaryField()

    start_time = models.DateTimeField()
    end_time = models.DateTimeField()

    class Meta:
        db_table = '"backtest"."results"'
        managed = False
        indexes = [
            models.Index(fields=["name", "mode", "direction", "resolution", "asset", "strategy"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.id})"


class BacktestRun(models.Model):
    id = models.AutoField(primary_key=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL,
                             on_delete=models.CASCADE, related_name="backtest_runs")
    name = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = '"backtest"."backtest_run"'
        managed = False


class BacktestMetricSelection(models.Model):
    id = models.AutoField(primary_key=True)
    backtest = models.ForeignKey(BacktestRun, on_delete=models.CASCADE,
                                 related_name="metric_selections")
    source = models.CharField(max_length=32)
    metric_id = models.IntegerField()

    class Meta:
        db_table = '"backtest"."backtest_metric_selection"'
        managed = False
        unique_together = ("backtest", "source", "metric_id")
