async function deleteCategory(btn) {

    const form = btn.closest('form');
    const globalError = form.querySelector('.errors__global__3');

    try {
        const formData = new FormData(form);
        const response = await fetch('/admin/materials/categories/', {
            method: 'DELETE',
            body: formData
        });
        const data = await response.json();

        if (!response.ok) {
            globalError.innerText = data.detail || 'Ошибка сервера';
            return;
        }

        if (data.status === 'error') {
            globalError.innerText = data.detail;
            return;
        }

        if (data.status === 'ok') {
            window.location.reload();
        }

    } catch (error) {
        globalError.innerText = 'Ошибка запроса ' + error;
        console.log(error);
    }
}