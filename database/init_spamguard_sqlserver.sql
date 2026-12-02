-- Khởi tạo cơ sở dữ liệu SQL Server cho Hệ thống Phân loại Email Spam / Ham (SpamGuard ML)
IF NOT EXISTS (SELECT name FROM sys.databases WHERE name = N'SpamGuard')
BEGIN
    CREATE DATABASE [SpamGuard];
END
GO

USE [SpamGuard];
GO

IF OBJECT_ID(N'dbo.SpamPredictions', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.SpamPredictions (
        PredictionId BIGINT IDENTITY(1,1) PRIMARY KEY,
        Sender NVARCHAR(150) NULL,
        Subject NVARCHAR(250) NULL,
        BodyPreview NVARCHAR(500) NOT NULL,
        PredictedLabel NVARCHAR(20) NOT NULL,
        PredictedClass INT NOT NULL,
        SpamProbability FLOAT NOT NULL,
        ConfidenceScore FLOAT NOT NULL,
        RiskCode NVARCHAR(40) NOT NULL,
        RiskLabel NVARCHAR(100) NOT NULL,
        Algorithm NVARCHAR(80) NOT NULL DEFAULT N'SVM',
        ProcessingMs FLOAT NOT NULL DEFAULT 0,
        PredictedAt DATETIME2 NOT NULL DEFAULT GETDATE(),
        Note NVARCHAR(250) NULL,
        CreatedAt DATETIME2 NOT NULL DEFAULT GETDATE()
    );

    CREATE INDEX IX_SpamPredictions_PredictedLabel ON dbo.SpamPredictions(PredictedLabel);
    CREATE INDEX IX_SpamPredictions_RiskCode ON dbo.SpamPredictions(RiskCode);
    CREATE INDEX IX_SpamPredictions_PredictedAt ON dbo.SpamPredictions(PredictedAt);
END
GO
