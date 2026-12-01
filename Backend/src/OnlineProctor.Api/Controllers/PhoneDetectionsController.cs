using System.Data.Common;
using Microsoft.AspNetCore.Mvc;
using OnlineProctor.Application.DTOs.PhoneDetections;
using OnlineProctor.Application.Interfaces;

namespace OnlineProctor.Api.Controllers;

[ApiController]
[Route("api/[controller]")]
public class PhoneDetectionsController : ControllerBase
{
    private readonly IPhoneDetectionService _service;

    public PhoneDetectionsController(IPhoneDetectionService service)
    {
        _service = service;
    }

    private ObjectResult DatabaseUnavailable(DbException ex) =>
        StatusCode(503, new
        {
            message = "Backend API đang chạy nhưng chưa kết nối được SQL Server. " +
                      "Hãy kiểm tra DefaultConnection trong appsettings.json hoặc script database/init_onlineproctor_sqlserver.sql. Chi tiết: " + ex.Message
        });

    [HttpGet]
    public async Task<IActionResult> GetAll([FromQuery] string? search, [FromQuery] string? label)
    {
        try
        {
            var list = await _service.GetAllAsync(search, label);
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
                return NotFound(new { message = "Không tìm thấy bản ghi phát hiện điện thoại." });
            }
            return Ok(item);
        }
        catch (DbException ex)
        {
            return DatabaseUnavailable(ex);
        }
    }

    [HttpPost]
    public async Task<IActionResult> Create([FromBody] CreatePhoneDetectionRequest request)
    {
        try
        {
            var created = await _service.CreateAsync(request);
            return CreatedAtAction(nameof(GetById), new { id = created.DetectionId }, created);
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
                return NotFound(new { message = "Không tìm thấy bản ghi để xóa." });
            }
            return Ok(new { message = "Xóa bản ghi thành công." });
        }
        catch (DbException ex)
        {
            return DatabaseUnavailable(ex);
        }
    }
}
