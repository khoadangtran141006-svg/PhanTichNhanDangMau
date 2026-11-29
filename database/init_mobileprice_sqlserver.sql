-- =====================================================================
-- KHOI TAO DATABASE VA BANG LUU LICH SU DU DOAN GIA DIEN THOAI
-- =====================================================================
IF NOT EXISTS (SELECT name FROM sys.databases WHERE name = 'MobilePrice')
BEGIN
    CREATE DATABASE MobilePrice;
    PRINT N'Da tao Database MobilePrice thanh cong!';
END
ELSE
BEGIN
    PRINT N'Database MobilePrice da ton tai.';
END
GO

USE MobilePrice;
GO

IF OBJECT_ID(N'dbo.PricePredictions', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.PricePredictions (
        PredictionId BIGINT IDENTITY(1,1) PRIMARY KEY,
        Brand NVARCHAR(60) NOT NULL,
        ModelName NVARCHAR(120) NULL,
        ProcessorBrand NVARCHAR(60) NOT NULL,
        RamGb FLOAT NOT NULL,
        StorageGb FLOAT NOT NULL,
        BatteryMah INT NOT NULL,
        ScreenInches FLOAT NOT NULL,
        BackCamMp FLOAT NOT NULL,
        FrontCamMp FLOAT NOT NULL,
        WeightG FLOAT NOT NULL,
        LaunchedYear INT NOT NULL,
        PredictedPriceUsd FLOAT NOT NULL,
        PredictedPriceVnd FLOAT NOT NULL,
        MinPriceUsd FLOAT NULL,
        MaxPriceUsd FLOAT NULL,
        SegmentCode NVARCHAR(30) NOT NULL,
        SegmentLabel NVARCHAR(80) NOT NULL,
        Algorithm NVARCHAR(80) NOT NULL DEFAULT N'RandomForestRegressor',
        ConfidenceScore FLOAT NOT NULL DEFAULT 0.90,
        PredictedAt DATETIME2 NOT NULL DEFAULT GETDATE(),
        Note NVARCHAR(250) NULL,
        CreatedAt DATETIME2 NOT NULL DEFAULT GETDATE()
    );

    CREATE INDEX IX_PricePredictions_Brand ON dbo.PricePredictions(Brand);
    CREATE INDEX IX_PricePredictions_SegmentCode ON dbo.PricePredictions(SegmentCode);
    CREATE INDEX IX_PricePredictions_PredictedAt ON dbo.PricePredictions(PredictedAt);
    PRINT N'Da tao bang PricePredictions thanh cong!';
END
ELSE
BEGIN
    PRINT N'Bang PricePredictions da ton tai.';
END
GO
