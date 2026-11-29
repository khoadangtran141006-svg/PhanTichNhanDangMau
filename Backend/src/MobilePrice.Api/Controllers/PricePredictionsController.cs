using System.Data.Common;
using Microsoft.AspNetCore.Mvc;
using MobilePrice.Application.DTOs.PricePredictions;
using MobilePrice.Application.Interfaces;

namespace MobilePrice.Api.Controllers;

[ApiController]
[Route("api/[controller]")]
public class PricePredictionsController : ControllerBase
{
    private readonly IPricePredictionService _service;

    public PricePredictionsController(IPricePredictionService service)
    {
        _service = service;
    }

    private ObjectResult DatabaseUnavailable(DbException ex) =>
        StatusCode(503, new
        {
            message = "Backend API đã chạy nhưng chưa kết nối được SQL Server. " +
                      "Hãy kiểm tra dịch vụ SQL Server đang bật, chuỗi DefaultConnection trong appsettings.json " +
                      "và đã chạy script database/init_mobileprice_sqlserver.sql. Chi tiết: " + ex.Message
        });

    [HttpGet]
    public async Task<IActionResult> GetAll([FromQuery] string? search, [FromQuery] string? segment)
    {
        try
        {
            var list = await _service.GetAllAsync(search, segment);
            return Ok(list);
        }
        catch (DbException ex)
        {
            return DatabaseUnavailable(ex);
        }
    }

    [HttpGet("stats")]
    public async Task<IActionResult> GetStats()
    {
        try
        {
            var stats = await _service.GetStatsAsync();
            return Ok(stats);
        }
        catch (DbException ex)
        {
            return DatabaseUnavailable(ex);
        }
    }

    [HttpGet("{id:long}")]
    public async Task<IActionResult> GetById(long id)
    {
        try
        {
            var item = await _service.GetByIdAsync(id);
            if (item == null)
            {
                return NotFound(new { message = "Không tìm thấy lượt dự đoán giá điện thoại." });
            }
            return Ok(item);
        }
        catch (DbException ex)
        {
            return DatabaseUnavailable(ex);
        }
    }

    [HttpPost]
    public async Task<IActionResult> Create([FromBody] CreatePricePredictionRequest request)
    {
        try
        {
            var created = await _service.CreateAsync(request);
            return CreatedAtAction(nameof(GetById), new { id = created.PredictionId }, created);
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new { message = ex.Message });
        }
        catch (DbException ex)
        {
            return DatabaseUnavailable(ex);
        }
    }

    [HttpDelete("{id:long}")]
    public async Task<IActionResult> Delete(long id)
    {
        try
        {
            var deleted = await _service.DeleteAsync(id);
            if (!deleted)
            {
                return NotFound(new { message = "Không tìm thấy bản ghi dự đoán để xóa." });
            }
            return Ok(new { message = "Xóa bản ghi thành công." });
        }
        catch (DbException ex)
        {
            return DatabaseUnavailable(ex);
        }
    }
}
