from django.contrib import admin
from userauths.models import User, Profile, MerkleTree

class UserAdmin(admin.ModelAdmin):
    search_fields  = ['full_name', 'username', 'email',  'phone', 'gender', 'department']
    list_display  = ['full_name', 'username', 'email',  'phone', 'gender', 'department']
    list_filter = ['department', 'gender']

class ProfileAdmin(admin.ModelAdmin):
    search_fields  = ['user__username', 'full_name']
    list_display = ['thumbnail', 'user', 'full_name', 'verified']

class MerkleTreeAdmin(admin.ModelAdmin):
    list_display = ['department', 'root', 'created_at', 'updated_at']
    readonly_fields = ['created_at', 'updated_at']
    search_fields = ['department']


admin.site.register(User, UserAdmin)
admin.site.register(Profile, ProfileAdmin)
admin.site.register(MerkleTree, MerkleTreeAdmin)