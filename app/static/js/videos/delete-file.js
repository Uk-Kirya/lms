async function deleteFileVideo(btn) {
    const form = btn.closest('form');
    const VIDEO_ID = form.querySelector('input[name="video_id"]').value;

    const formData = new FormData();
    const csrf = form.querySelector('input[name="csrf_token"]');

    formData.append('csrf_token', csrf.value);

    const deleteFileErrorBlock = document.getElementById('deleteFileErrorBlock');

    try {
        const response = await fetch(`/admin/materials/delete-file-from-video/${VIDEO_ID}`, {
            method: 'DELETE',
            body: formData
        });

        const data = await response.json();

        if (!response.ok) {
            deleteFileErrorBlock.innerText = 'Ошибка сети';
            return;
        }

        if (data.status === 'error') {
            deleteFileErrorBlock.innerText = data.message;
            return;
        }

        if (data.status === 'ok') {
            window.location.reload();
        }

    } catch (error) {
        deleteFileErrorBlock.innerText = 'Ошибка запроса ' + error;
        console.log(error);
    }
}