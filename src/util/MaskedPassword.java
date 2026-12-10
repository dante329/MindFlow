package util;

import exception.BusinessException;
import exception.EndOfInputException;

import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Locale;

final class MaskedPassword {
    private MaskedPassword() {
    }

    static String read() {
        try {
            if (System.getProperty("os.name").toLowerCase(Locale.ROOT).startsWith("windows")) {
                return readOnWindows();
            }
            return readOnUnix();
        } catch (IOException e) {
            throw new BusinessException("无法读取密码，请在系统终端里运行程序。");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new EndOfInputException();
        }
    }

    private static String readOnWindows() throws IOException, InterruptedException {
        // 星号写到终端，密码通过子进程的输出管道交回 Java。
        String script = """
                $ErrorActionPreference = 'Stop'
                $password = New-Object System.Text.StringBuilder
                while ($true) {
                    $key = [Console]::ReadKey($true)
                    if ($key.Key -eq [ConsoleKey]::Enter) { break }
                    if ($key.Key -eq [ConsoleKey]::Backspace) {
                        if ($password.Length -gt 0) {
                            $password.Length--
                            [Console]::Error.Write("`b `b")
                        }
                    } elseif ($key.KeyChar -eq [char]26) {
                        [Console]::Error.WriteLine()
                        exit 2
                    } elseif (-not [char]::IsControl($key.KeyChar)) {
                        [void]$password.Append($key.KeyChar)
                        [Console]::Error.Write('*')
                    }
                }
                [Console]::Error.WriteLine()
                $bytes = [Text.Encoding]::UTF8.GetBytes($password.ToString())
                $output = [Console]::OpenStandardOutput()
                $output.Write($bytes, 0, $bytes.Length)
                $output.Flush()
                """;
        String encoded = Base64.getEncoder().encodeToString(script.getBytes(StandardCharsets.UTF_16LE));
        String shell = System.getenv("SystemRoot") + "\\System32\\WindowsPowerShell\\v1.0\\powershell.exe";
        Process process = new ProcessBuilder(shell, "-NoLogo", "-NoProfile", "-EncodedCommand", encoded)
                .redirectInput(ProcessBuilder.Redirect.INHERIT)
                .redirectError(ProcessBuilder.Redirect.INHERIT)
                .start();
        try (var output = process.getInputStream()) {
            byte[] password = output.readAllBytes();
            int exit = process.waitFor();
            if (exit == 2) {
                throw new EndOfInputException();
            }
            if (exit != 0) {
                throw new IOException("PowerShell failed to read console input");
            }
            return new String(password, StandardCharsets.UTF_8);
        } finally {
            process.destroy();
        }
    }

    private static String readOnUnix() throws IOException, InterruptedException {
        String mode = terminalMode("-g");
        try (var input = new InputStreamReader(new FileInputStream("/dev/tty"), System.console().charset())) {
            terminalMode("-echo", "-icanon", "-isig", "min", "1", "time", "0");
            StringBuilder password = new StringBuilder();
            int ch;
            while ((ch = input.read()) != '\n' && ch != '\r') {
                if (ch == -1 || ch == 3 || ch == 4 || ch == 26) {
                    throw new EndOfInputException();
                }
                if (ch == '\b' || ch == 127) {
                    if (!password.isEmpty()) {
                        password.setLength(password.length() - 1);
                        System.out.print("\b \b");
                    }
                } else if (!Character.isISOControl(ch)) {
                    password.append((char) ch);
                    System.out.print('*');
                }
                System.out.flush();
            }
            return password.toString();
        } finally {
            terminalMode(mode);
            System.out.println();
        }
    }

    private static String terminalMode(String... args) throws IOException, InterruptedException {
        String[] command = new String[args.length + 1];
        command[0] = "stty";
        System.arraycopy(args, 0, command, 1, args.length);
        Process stty = new ProcessBuilder(command)
                .redirectInput(new java.io.File("/dev/tty"))
                .redirectError(ProcessBuilder.Redirect.INHERIT)
                .start();
        try (var output = stty.getInputStream()) {
            String result = new String(output.readAllBytes(), StandardCharsets.US_ASCII).trim();
            if (stty.waitFor() != 0) {
                throw new IOException("stty failed");
            }
            return result;
        }
    }
}
