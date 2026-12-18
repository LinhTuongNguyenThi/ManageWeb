from django.conf import settings
from django.db import models
from django.db.models import Q


class ImportJob(models.Model):
    """
    Đại diện cho một lần nhập dữ liệu lớn.
    Một Job có thể chứa nhiều file.
    """

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Chờ xử lý'
        VALIDATING = 'VALIDATING', 'Đang kiểm tra'
        READY = 'READY', 'Sẵn sàng nhập'
        RUNNING = 'RUNNING', 'Đang nhập'
        PAUSED = 'PAUSED', 'Đã tạm dừng'
        COMPLETED = 'COMPLETED', 'Hoàn thành'
        FAILED = 'FAILED', 'Thất bại'
        CANCELLED = 'CANCELLED', 'Đã hủy'

    name = models.CharField(
        max_length=255,
        verbose_name='Tên đợt nhập'
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='import_jobs'
    )

    total_rows = models.BigIntegerField(default=0)
    processed_rows = models.BigIntegerField(default=0)
    success_rows = models.BigIntegerField(default=0)
    error_rows = models.BigIntegerField(default=0)

    configuration = models.JSONField(
        default=dict,
        blank=True
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'DATA_IMPORT_JOB'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} ({self.status})'


class ImportFile(models.Model):
    """
    Một file Excel hoặc CSV thuộc một ImportJob.
    """

    class Status(models.TextChoices):
        UPLOADED = 'UPLOADED', 'Đã tải lên'
        VALIDATING = 'VALIDATING', 'Đang kiểm tra'
        READY = 'READY', 'Sẵn sàng'
        RUNNING = 'RUNNING', 'Đang xử lý'
        COMPLETED = 'COMPLETED', 'Hoàn thành'
        FAILED = 'FAILED', 'Thất bại'

    job = models.ForeignKey(
        ImportJob,
        on_delete=models.CASCADE,
        related_name='files'
    )

    file = models.FileField(
        upload_to='data_import/%Y/%m/'
    )

    original_name = models.CharField(max_length=255)

    file_format = models.CharField(
        max_length=10,
        choices=[
            ('CSV', 'CSV'),
            ('XLSX', 'Excel XLSX'),
        ]
    )

    file_size = models.BigIntegerField(default=0)

    sha256 = models.CharField(
        max_length=64,
        blank=True,
        db_index=True
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.UPLOADED,
        db_index=True
    )

    total_rows = models.BigIntegerField(default=0)
    processed_rows = models.BigIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'DATA_IMPORT_FILE'
        ordering = ['id']

    def __str__(self):
        return self.original_name


class ImportBatch(models.Model):
    """
    Một lô dữ liệu được xử lý độc lập.
    Ví dụ: mỗi batch chứa 5.000 dòng.
    """

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Chờ xử lý'
        RUNNING = 'RUNNING', 'Đang xử lý'
        COMPLETED = 'COMPLETED', 'Hoàn thành'
        FAILED = 'FAILED', 'Thất bại'

    import_file = models.ForeignKey(
        ImportFile,
        on_delete=models.CASCADE,
        related_name='batches'
    )

    sheet_name = models.CharField(
        max_length=255,
        blank=True
    )

    batch_number = models.PositiveIntegerField()

    start_row = models.BigIntegerField()
    end_row = models.BigIntegerField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True
    )

    total_rows = models.PositiveIntegerField(default=0)
    success_rows = models.PositiveIntegerField(default=0)
    error_rows = models.PositiveIntegerField(default=0)

    started_at = models.DateTimeField(
        null=True,
        blank=True
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'DATA_IMPORT_BATCH'
        ordering = ['import_file_id', 'batch_number']
        constraints = [
            models.UniqueConstraint(
                fields=['import_file', 'sheet_name', 'batch_number'],
                name='unique_import_file_sheet_batch'
            )
        ]

    def __str__(self):
        return (
            f'{self.import_file.original_name} - '
            f'{self.sheet_name} - Batch {self.batch_number}'
        )


class ImportRowError(models.Model):
    """
    Lưu lỗi theo từng dòng dữ liệu để người quản trị có thể tra cứu,
    xuất báo cáo lỗi và sửa dữ liệu nguồn.
    """

    batch = models.ForeignKey(
        ImportBatch,
        on_delete=models.CASCADE,
        related_name='errors'
    )

    row_number = models.BigIntegerField()

    column_name = models.CharField(
        max_length=255,
        blank=True
    )

    error_code = models.CharField(
        max_length=100,
        blank=True
    )

    error_message = models.TextField()

    raw_data = models.JSONField(
        default=dict,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'DATA_IMPORT_ROW_ERROR'
        indexes = [
            models.Index(
                fields=['batch', 'row_number'],
                name='idx_import_error_row'
            )
        ]

    def __str__(self):
        return f'Batch {self.batch_id} - Dòng {self.row_number}'




class ImportReference(models.Model):
    """
    Lưu mã tham chiếu giữa các sheet trong một file nhập dữ liệu.

    Ví dụ:
    - Sheet CHU_NUOI: MaChuNuoiFile = CN001
    - Sheet THU_CUNG: MaChuNuoiFile = CN001

    Nhờ đó có thể kiểm tra thú cưng đang tham chiếu
    đến chủ nuôi nào.
    """

    import_file = models.ForeignKey(
        ImportFile,
        on_delete=models.CASCADE,
        related_name="references",
        db_column="ImportFileID",
    )

    sheet_name = models.CharField(
        max_length=100,
        db_column="SheetName",
    )

    external_key = models.CharField(
        max_length=255,
        db_column="ExternalKey",
    )

    source_row_number = models.PositiveIntegerField(
        db_column="SourceRowNumber",
    )

    target_pk = models.BigIntegerField(
        null=True,
        blank=True,
        db_index=True,
        db_column="TargetPK",
        verbose_name="ID bản ghi đích",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_column="CreatedAt",
    )

    class Meta:
        db_table = "DATA_IMPORT_REFERENCE"

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "import_file",
                    "sheet_name",
                    "external_key",
                ],
                name="uq_import_reference_key",
            ),
        ]

        indexes = [
            models.Index(
                fields=["import_file", "sheet_name"],
                name="idx_import_ref_file_sheet",
            ),
        ]

    def __str__(self):
        return (
            f"{self.sheet_name}: {self.external_key}"
        )


class ImportUniqueValue(models.Model):
    """
    Lưu các giá trị cần kiểm tra trùng trong một file nhập.

    Ví dụ:
    - chu_nuoi / so_dien_thoai / 0912345678
    - chu_nuoi / email / a@example.com

    Cho phép lưu nhiều dòng có cùng giá trị để phát hiện
    dữ liệu trùng xuyên nhiều batch.
    """

    import_file = models.ForeignKey(
        "data_import.ImportFile",
        on_delete=models.CASCADE,
        related_name="unique_values",
    )

    entity = models.CharField(
        max_length=50,
    )

    field_name = models.CharField(
        max_length=100,
    )

    normalized_value = models.CharField(
        max_length=255,
    )

    source_row_number = models.PositiveIntegerField()

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "DATA_IMPORT_UNIQUE_VALUE"

        indexes = [
            models.Index(
                fields=[
                    "import_file",
                    "entity",
                    "field_name",
                    "normalized_value",
                ],
                name="idx_import_unique_lookup",
            ),
        ]

        ordering = [
            "entity",
            "field_name",
            "normalized_value",
            "source_row_number",
        ]

    def __str__(self):
        return (
            f"{self.entity}.{self.field_name}: "
            f"{self.normalized_value}"
        )