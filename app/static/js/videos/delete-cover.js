async function deleteCoverVideo(btn) {
    const form = btn.closest('form');
    const VIDEO_ID = form.querySelector('input[name="video_id"]').value;

    const formData = new FormData();
    const csrf = form.querySelector('input[name="csrf_token"]');

    formData.append('csrf_token', csrf.value);

    const deleteCoverErrorBlock = document.getElementById('deleteCoverErrorBlock');

    try {
        const response = await fetch(`/admin/materials/delete-video-cover/${VIDEO_ID}`, {
            method: 'DELETE',
            body: formData
        });

        const data = await response.json();

        if (!response.ok) {
            deleteCoverErrorBlock.innerText = 'Ошибка сети';
            return;
        }

        if (data.status === 'error') {
            deleteCoverErrorBlock.innerText = data.message;
            return;
        }

        if (data.status === 'ok') {
            window.location.reload();
        }

    } catch (error) {
        deleteCoverErrorBlock.innerText = 'Ошибка запроса ' + error;
        console.log(error);
    }
}