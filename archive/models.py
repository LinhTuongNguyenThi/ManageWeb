from django.db import models
from django.contrib.auth.models import User
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType


class ArchiveLog(models.Model):

    ACTION_CHOICES = [
        ('ARCHIVE', 'Lưu trữ'),
        ('RESTORE', 'Khôi phục'),
    ]

    id = models.BigAutoField(primary_key=True)

    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.PROTECT,
        related_name='archive_logs'
    )

    object_id = models.PositiveBigIntegerField()

    content_object = GenericForeignKey(
        'content_type',
        'object_id'
    )

    action = models.CharField(
        max_length=10,
        choices=ACTION_CHOICES
    )

    performed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='archive_actions'
    )

    reason = models.TextField(
        blank=True,
        default=''
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        db_table = 'ARCHIVE_LOG'
        verbose_name = 'Nhật ký lưu trữ'
        verbose_name_plural = 'Nhật ký lưu trữ'
        ordering = ['-created_at']

        indexes = [
            models.Index(
                fields=['content_type', 'object_id'],
                name='idx_archive_object'
            ),
            models.Index(
                fields=['action', 'created_at'],
                name='idx_archive_action'
            ),
        ]

    def __str__(self):
        return (
            f'{self.get_action_display()} - '
            f'{self.content_type} #{self.object_id}'
        )