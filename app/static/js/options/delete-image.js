async function deleteImageOption(btn) {
    const form = btn.closest('form');
    const OPTION_ID = form.querySelector('input[name="option_id"]').value;

    const formData = new FormData();
    const csrf = form.querySelector('input[name="csrf_token"]');

    formData.append('csrf_token', csrf.value);

    const deleteCoverErrorBlock = document.getElementById('deleteCoverErrorBlock');

    try {
        const response = await fetch(`/admin/content/delete-image-option/${OPTION_ID}`, {
            method: 'DELETE',
            body: formData
        });

        // Сначала проверяем, что ответ - JSON
        const contentType = response.headers.get("content-type");
        if (!contentType || !contentType.includes("application/json")) {
            deleteCoverErrorBlock.innerText = 'Сервер вернул не JSON ответ';
            return;
        }

        const data = await response.json();

        if (!response.ok) {
            deleteCoverErrorBlock.innerText = data.message || 'Ошибка сети';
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
        deleteCoverErrorBlock.innerText = 'Ошибка запроса: ' + error.message;
        console.error('Error:', error);
    }
}