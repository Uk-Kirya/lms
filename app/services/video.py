import subprocess
import json


async def get_video_duration(file_path: str) -> int | None:

    try:

        result = subprocess.run(
            [
                'ffprobe',
                '-v', 'quiet',
                '-print_format', 'json',
                '-show_format',
                file_path
            ],
            capture_output=True,
            text=True
        )

        data = json.loads(result.stdout)

        duration = float(data['format']['duration'])

        return int(duration)

    except Exception:
        return None
