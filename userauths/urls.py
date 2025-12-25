from django.urls import path 
from userauths import views 

app_name = "userauths"

urlpatterns = [
    path("sign-up/", views.RegisterView, name="sign-up"),
    path("sign-in/", views.loginViewTemp, name="sign-in"),
    path("sign-out/", views.LogoutView, name="sign-out"),
    path("api/get-commitment/", views.get_commitment, name="get-commitment"),
    path("merkle/view/", views.view_merkle_data, name="view-merkle-data"),
    path("merkle/list/", views.list_merkle_files, name="list-merkle-files"),
    path("merkle/sync/", views.sync_users_to_merkle, name="sync-users-to-merkle"),
    path("merkle/refresh/", views.refresh_merkle_tree, name="refresh-merkle-tree"),
    path("merkle/", views.merkle_viewer_page, name="merkle-viewer"),
]