namespace SpamGuard.Application.DTOs.SpamPredictions;

public class CreateSpamPredictionRequest
{
    public string? Sender { get; set; }
    public string? Subject { get; set; }
    public string BodyPreview { get; set; } = string.Empty;
    public string PredictedLabel { get; set; } = "ham";
    public int PredictedClass { get; set; }
    public double SpamProbability { get; set; }
    public double ConfidenceScore { get; set; }
    public string RiskCode { get; set; } = "SafeHam";
    public string RiskLabel { get; set; } = string.Empty;
    public string Algorithm { get; set; } = "SVM";
    public double ProcessingMs { get; set; }
    public DateTime? PredictedAt { get; set; }
    public string? Note { get; set; }
}
