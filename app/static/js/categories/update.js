async function saveCategory(btn) {
    try {
        const form = btn.closest('form');

        form.querySelectorAll('[id^="error_2_"]').forEach(el => el.innerText = '');

        form.querySelectorAll('.form-control').forEach(el => {
            el.classList.remove('is-invalid');
        });

        const formData = new FormData(form);

        const response = await fetch('/admin/materials/categories/', {
            method: 'PATCH',
            body: formData
        });

        const data = await response.json();

        if (data.status === 'error') {
            showValidationErrors(form, data.detail);
            return;
        }

        if (data.status === 'ok') {
            window.location.reload();
        }

    } catch (error) {
        const globalError = form.querySelector('#errors__global__2');
        if (globalError) {
            globalError.innerText = 'Ошибка запроса ' + error;
        }
        console.log(error);
    }
}

function showValidationErrors(form, errors) {
    errors.forEach(err => {
        const field = err[0];
        const message = err[1];

        const globalBlock = form.querySelector('#errors__global__2');
        if (globalBlock) globalBlock.innerText = '';

        const errorBlock = form.querySelector(`#error_2_${field}`);
        if (errorBlock) {
            errorBlock.innerText = message;
        } else if (globalBlock) {
            globalBlock.innerText += message + '\n';
        }

        const inputField = form.querySelector(`[name="${field}"]`);
        if (inputField) {
            inputField.classList.add('is-invalid');
        }
    });
}