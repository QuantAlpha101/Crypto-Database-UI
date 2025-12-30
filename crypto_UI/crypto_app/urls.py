# metrics_app/urls.py
from django.urls import path
from . import views
urlpatterns = [
    path("", views.home, name="home"),

    path("metric-parameters/", views.metric_parameter_list, name="metric_parameter_list"),
    path("metric/select/", views.metric_select, name="metric_select"),
    
   
    path("metric/edit/<int:metric_id>/", views.metric_edit, name="metric_edit"),
    path("metric/<path:metric_name>/", views.view_metric, name="view_metric"),
    
    



    path("metrics/", views.metric_list, name="metric_list"),
    

    # urls.py


   


   

    path("backtests/", views.backtest_list, name="backtest_list"),
]
