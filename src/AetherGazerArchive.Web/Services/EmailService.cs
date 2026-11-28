using MailKit.Net.Smtp;
using MailKit.Security;
using Microsoft.Extensions.Options;
using MimeKit;

namespace AetherGazerArchive.Web.Services;

public sealed class SmtpOptions
{
    public string Host { get; set; } = "";
    public int Port { get; set; } = 465;
    public string Username { get; set; } = "";
    public string Password { get; set; } = "";
    public string FromAddress { get; set; } = "";
    public string FromName { get; set; } = "深空之眼档案馆";
    public bool UseSsl { get; set; } = true;
    public bool AllowDevFallback { get; set; } = true;
}

public sealed record EmailSendResult(bool Success, bool IsDevFallback, string? DevCode, string Message);

public sealed class EmailService(IOptions<SmtpOptions> options, ILogger<EmailService> logger)
{
    private readonly SmtpOptions _opt = options.Value;

    public bool IsConfigured =>
        !string.IsNullOrWhiteSpace(_opt.Host) &&
        !string.IsNullOrWhiteSpace(_opt.FromAddress);

    public async Task<EmailSendResult> SendVerificationCodeAsync(
        string toEmail,
        string code,
        string purpose,
        CancellationToken ct = default)
    {
        var actionName = purpose switch
        {
            "register" => "注册账号",
            "login" => "邮箱验证码登录",
            "reset" => "重置登录密码",
            _ => "邮箱验证"
        };

        if (!IsConfigured)
        {
            logger.LogInformation("SMTP not configured; verification code for {Email} ({Purpose}): {Code}", toEmail, purpose, code);
            if (_opt.AllowDevFallback)
            {
                return new EmailSendResult(
                    true,
                    true,
                    code,
                    "当前服务器尚未配置 SMTP 发信服务，已启用测试兜底模式（配置环境变量后将自动发送真实邮件）");
            }

            return new EmailSendResult(false, false, null, "邮件服务尚未配置，请联系管理员");
        }

        try
        {
            var msg = new MimeMessage();
            msg.From.Add(new MailboxAddress(string.IsNullOrWhiteSpace(_opt.FromName) ? "深空之眼档案馆" : _opt.FromName, _opt.FromAddress.Trim()));
            msg.To.Add(MailboxAddress.Parse(toEmail));
            msg.Subject = $"【深空之眼档案馆】{actionName}验证码：{code}";

            var bodyBuilder = new BodyBuilder
            {
                TextBody = $"管理员您好：\n\n您正在深空之眼档案馆进行「{actionName}」，本次邮箱验证码为：\n\n{code}\n\n验证码 10 分钟内有效，请勿泄露给他人。若非本人操作，请忽略此邮件。\n",
                HtmlBody = $"""
                    <div style="font-family:'PingFang SC','Microsoft YaHei',sans-serif;max-width:520px;margin:0 auto;padding:24px;background:#0d152a;color:#e6eefc;border-radius:14px;border:1px solid #26395c">
                      <h2 style="margin:0 0 12px;color:#f5d67b;font-size:20px">深空之眼档案馆 · {actionName}</h2>
                      <p style="margin:0 0 16px;font-size:14px;line-height:1.7;color:#c7d4eb">管理员您好，您本次申请的邮箱验证码为（10 分钟内有效）：</p>
                      <div style="margin:18px 0;padding:14px 20px;text-align:center;font-size:30px;font-weight:800;letter-spacing:8px;color:#57c7e3;background:#081120;border-radius:10px;border:1px solid #2a436e">{code}</div>
                      <p style="margin:16px 0 0;font-size:12px;line-height:1.6;color:#8a9bb8">请勿向他人泄露验证码。如非本人操作，可放心忽略本邮件。</p>
                    </div>
                    """
            };
            msg.Body = bodyBuilder.ToMessageBody();

            using var client = new SmtpClient();
            var socketOpt = _opt.UseSsl
                ? (_opt.Port == 465 ? SecureSocketOptions.SslOnConnect : SecureSocketOptions.StartTls)
                : SecureSocketOptions.Auto;
            await client.ConnectAsync(_opt.Host.Trim(), _opt.Port > 0 ? _opt.Port : 465, socketOpt, ct);
            if (!string.IsNullOrWhiteSpace(_opt.Username))
            {
                await client.AuthenticateAsync(_opt.Username.Trim(), _opt.Password ?? "", ct);
            }
            await client.SendAsync(new MailKit.SendRequest(msg), ct);
            await client.DisconnectAsync(true, ct);

            return new EmailSendResult(true, false, null, "验证码已发送至您的邮箱，请注意查收（10 分钟内有效）");
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "Failed to send verification email to {Email}", toEmail);
            return new EmailSendResult(false, false, null, "邮件发送失败，请稍后重试或联系站长检查 SMTP 配置");
        }
    }
}
