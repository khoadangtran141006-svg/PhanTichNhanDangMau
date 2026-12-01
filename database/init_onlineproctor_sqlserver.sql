-- Khởi tạo cơ sở dữ liệu SQL Server cho Hệ thống Phát hiện Điện thoại khi Học Online
IF NOT EXISTS (SELECT name FROM sys.databases WHERE name = N'OnlineProctor')
BEGIN
    CREATE DATABASE [OnlineProctor];
END
GO

USE [OnlineProctor];
GO

IF OBJECT_ID(N'dbo.PhoneDetections', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.PhoneDetections (
        DetectionId BIGINT IDENTITY(1,1) PRIMARY KEY,
        StudentCode NVARCHAR(60) NULL,
        SessionName NVARCHAR(120) NULL,
        SourceType NVARCHAR(40) NOT NULL DEFAULT N'upload',
        ImageName NVARCHAR(180) NULL,
        PredictedLabel NVARCHAR(30) NOT NULL,
        PredictedClass INT NOT NULL,
        StatusLabel NVARCHAR(100) NOT NULL,
        PhoneProbability FLOAT NOT NULL,
        ConfidenceScore FLOAT NOT NULL,
        Algorithm NVARCHAR(80) NOT NULL DEFAULT N'SVMClassifier',
        FeatureDimension INT NOT NULL DEFAULT 2164,
        ProcessingMs FLOAT NOT NULL DEFAULT 0,
        DetectedAt DATETIME2 NOT NULL DEFAULT GETDATE(),
        Note NVARCHAR(250) NULL,
        CreatedAt DATETIME2 NOT NULL DEFAULT GETDATE()
    );

    CREATE INDEX IX_PhoneDetections_PredictedLabel ON dbo.PhoneDetections(PredictedLabel);
    CREATE INDEX IX_PhoneDetections_SourceType ON dbo.PhoneDetections(SourceType);
    CREATE INDEX IX_PhoneDetections_DetectedAt ON dbo.PhoneDetections(DetectedAt);
END
GO
