async function deleteVideo(btn) {
    const form = btn.closest('form');
    const VIDEO_ID = form.querySelector('input[name="video_id"]').value;

    const formData = new FormData();
    const csrf = form.querySelector('input[name="csrf_token"]');

    formData.append('csrf_token', csrf.value);

    const deleteVideoErrorBlock = document.getElementById('deleteVideoErrorBlock');

    try {
        const response = await fetch(`/admin/materials/delete-video-file/${VIDEO_ID}`, {
            method: 'DELETE',
            body: formData
        });

        const data = await response.json();

        if (!response.ok) {
            deleteVideoErrorBlock.innerText = 'Ошибка сети';
            return;
        }

        if (data.status === 'error') {
            deleteVideoErrorBlock.innerText = data.message;
            return;
        }

        if (data.status === 'ok') {
            window.location.reload();
        }

    } catch (error) {
        deleteVideoErrorBlock.innerText = 'Ошибка запроса ' + error;
        console.log(error);
    }
}