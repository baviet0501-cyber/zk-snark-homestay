from django.db import models
from django.contrib.auth.models import AbstractUser 
from django.db.models.signals import post_save
from django.utils.html import mark_safe
from django_ckeditor_5.fields import CKEditor5Field
from django.dispatch import receiver


from PIL import Image
from shortuuid.django_fields import ShortUUIDField
import os 


IDENTITY_TYPE = (
    ("national_id_card", "National ID Card"),
    ("drivers_licence", "Drives Licence"),
    ("international_passport", "International Passport")
)

GENDER = (
    ("female", "Female"),
    ("male", "Male"),
)

TITLE = (
    ("Mr", "Mr"),
    ("Mrs", "Mrs"),
    ("Miss", "Miss"),
)


def user_directory_path(instance, filename):
    ext = filename.split('.')[-1]
    filename = "%s.%s" % (instance.user.id, ext)
    return 'user_{0}/{1}'.format(instance.user.id,  filename)

DEPARTMENT_CHOICES = (
    ("sales", "Sales"),
    ("it", "IT"),
    ("hr", "HR"),
    ("finance", "Finance"),
    ("marketing", "Marketing"),
)

class User(AbstractUser):
    full_name = models.CharField(max_length=1000, null=True, blank=True)
    username = models.CharField(max_length=100, null=True, blank=True)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=100, null=True, blank=True)
    gender = models.CharField(max_length=100, choices=GENDER, null=True, blank=True)
    
    # Department for role-based access
    department = models.CharField(max_length=50, choices=DEPARTMENT_CHOICES, null=True, blank=True,
                                  help_text="Department/role for Merkle tree grouping")

    otp = models.CharField(max_length=100, null=True, blank=True)
    
    # ZK-SNARK commitment for authentication
    zk_commitment = models.CharField(max_length=255, null=True, blank=True, 
                                     help_text="ZK commitment (hash of secret) for ZK-SNARK authentication")
    
    # Secret key (hashed) for Merkle tree - NOT the actual password
    zk_secret_hash = models.CharField(max_length=255, null=True, blank=True,
                                      help_text="Hash of secret key for Merkle tree (not the actual secret)")

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ['username']

    def __str__(self):
        return self.username



class Profile(models.Model):
    pid = ShortUUIDField(length=7, max_length=25, alphabet="abcdefghijklmnopqrstuvxyz123")
    image = models.ImageField(upload_to=user_directory_path, default="default.jpg", null=True, blank=True)
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    full_name = models.CharField(max_length=1000, null=True, blank=True)
    phone = models.CharField(max_length=100, null=True, blank=True)
    gender = models.CharField(max_length=100, choices=GENDER, null=True, blank=True)


    country = models.CharField(max_length=100, null=True, blank=True)
    city = models.CharField(max_length=100, null=True, blank=True)
    state = models.CharField(max_length=100, null=True, blank=True)
    address = models.CharField(max_length=1000, null=True, blank=True)
    
    identity_type = models.CharField(choices=IDENTITY_TYPE, default="national_id_card", max_length=100, null=True, blank=True)
    identity_image = models.ImageField(upload_to=user_directory_path, default="id.jpg", null=True, blank=True)

    facebook = models.URLField(default="https://facebook.com/", null=True, blank=True)
    twitter = models.URLField(default="https://twitter.com/", null=True, blank=True)
    wallet = models.DecimalField(decimal_places=0, max_digits=12, default=0)
    verified = models.BooleanField(default=False)
    date = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    class Meta:
        ordering = ["-date"]

    def __str__(self):
        if self.full_name:
            return f"{self.full_name}"
        else:
            return f"{self.user.username}"
        
    def save(self, *args, **kwargs):
        if self.full_name == "" or self.full_name == None:
            self.full_name = self.user.username
            
        super(Profile, self).save(*args, **kwargs) 
    
    def thumbnail(self):
        return mark_safe('<img src="/media/%s" width="50" height="50" object-fit:"cover" />' % (self.image))

    
    
def create_user_profile(sender, instance, created, **kwargs):
	if created:
		Profile.objects.create(user=instance)

def save_user_profile(sender, instance, **kwargs):
	# Only save profile if it exists
	# This prevents errors when user is saved but profile doesn't exist yet
	if hasattr(instance, 'profile'):
		try:
			instance.profile.save()
		except Profile.DoesNotExist:
			# If profile doesn't exist, create it
			Profile.objects.create(user=instance)


post_save.connect(create_user_profile, sender=User)
post_save.connect(save_user_profile, sender=User)


@receiver(models.signals.pre_delete, sender=Profile)
def delete_image_file(sender, instance, **kwargs):
    if instance.image:
        image_path = instance.image.path
        if os.path.exists(image_path):
            os.remove(image_path)


@receiver(models.signals.post_delete, sender=User)
def update_merkle_tree_on_user_delete(sender, instance, **kwargs):
    """
    Khi xóa user:
    - Nếu còn users khác trong department có zk_commitment -> cập nhật Merkle tree
    - Nếu không còn user nào trong department có zk_commitment -> xóa luôn Merkle tree
    """
    if instance.department and instance.zk_commitment:
        try:
            # Kiểm tra còn user nào trong department không
            remaining_users = User.objects.filter(
                department=instance.department, 
                zk_commitment__isnull=False
            ).count()
            
            import logging
            logger = logging.getLogger(__name__)
            
            if remaining_users == 0:
                # Không còn user nào -> xóa Merkle tree
                from userauths.models import MerkleTree
                deleted_count, _ = MerkleTree.objects.filter(department=instance.department).delete()
                if deleted_count > 0:
                    logger.info(f"🗑️ Deleted Merkle tree for {instance.department} (no users remaining)")
            else:
                # Còn users -> cập nhật Merkle tree
                from userauths.merkle_utils import update_merkle_tree
                update_merkle_tree(instance.department)
                logger.info(f"✅ Updated Merkle tree for {instance.department} after deleting user {instance.email} ({remaining_users} users remaining)")
                
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"❌ Failed to update Merkle tree after deleting user: {e}")


@receiver(models.signals.post_save, sender=User)
def update_merkle_tree_on_user_save(sender, instance, created, **kwargs):
    """
    Tự động cập nhật Merkle tree khi tạo hoặc sửa user có zk_commitment.
    """
    if instance.department and instance.zk_commitment:
        try:
            from userauths.merkle_utils import update_merkle_tree
            update_merkle_tree(instance.department)
            import logging
            logger = logging.getLogger(__name__)
            action = "created" if created else "updated"
            logger.info(f"✅ Auto-updated Merkle tree for {instance.department} after {action} user {instance.email}")
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"❌ Failed to update Merkle tree after saving user: {e}")


class MerkleTree(models.Model):
    """
    Model để lưu Merkle tree data cho từng department.
    Liên kết với User: khi xóa MerkleTree sẽ xóa tất cả users trong department đó.
    """
    department = models.CharField(max_length=50, choices=DEPARTMENT_CHOICES, unique=True,
                                 help_text="Department name (sales, it, etc.)")
    root = models.CharField(max_length=255, help_text="Merkle root hash")
    leaves = models.JSONField(default=list, help_text="Array of leaf hashes")
    emails = models.JSONField(default=list, help_text="Array of email hashes")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['department']
        verbose_name = "Merkle Tree"
        verbose_name_plural = "Merkle Trees"
    
    def __str__(self):
        return f"Merkle Tree - {self.department}"
    
    def delete(self, *args, **kwargs):
        """
        Khi xóa Merkle Tree, xóa tất cả users thuộc department này (có zk_commitment).
        """
        department = self.department
        # Xóa tất cả users thuộc department này có zk_commitment
        users_to_delete = User.objects.filter(department=department, zk_commitment__isnull=False)
        count = users_to_delete.count()
        
        # Tạm thời ngắt signal để tránh vòng lặp vô hạn
        from django.db.models.signals import post_delete
        post_delete.disconnect(update_merkle_tree_on_user_delete, sender=User)
        
        users_to_delete.delete()
        
        # Kết nối lại signal
        post_delete.connect(update_merkle_tree_on_user_delete, sender=User)
        
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"🗑️ Deleted {count} users from department {department} along with Merkle Tree")
        
        super().delete(*args, **kwargs)

