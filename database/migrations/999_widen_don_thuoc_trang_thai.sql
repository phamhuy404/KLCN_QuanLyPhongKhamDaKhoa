-- Mở rộng cột trang_thai của bảng don_thuoc để lưu được trạng thái duyệt/từ chối đầy đủ
IF EXISTS (
    SELECT 1
    FROM sys.columns
    WHERE object_id = OBJECT_ID('don_thuoc')
      AND name = 'trang_thai'
      AND max_length > 0
      AND max_length < 300
)
BEGIN
    UPDATE don_thuoc SET trang_thai = N'Đã cấp thuốc' WHERE trang_thai IS NULL;
    ALTER TABLE don_thuoc ALTER COLUMN trang_thai NVARCHAR(150) NOT NULL;
END
GO
