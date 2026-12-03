async function addNewCategory() {
    try {

        document.querySelectorAll('[id^="error_"]').forEach(el => el.innerText = '');

        document.querySelectorAll('.form-control').forEach(el => {
            el.classList.remove('is-invalid');
        });

        const add_form = document.querySelector('#add_category_form');
        const formData = new FormData(add_form);

        const response = await fetch('/admin/materials/categories/', { method: 'POST', body: formData });
        const data = await response.json();

        if (data.status === 'error') {
            showValidationErrorsAddForm(add_form, data.detail);
            return;
        }

        if(data.status === 'ok') {
            window.location.reload();
        }

    } catch (error) {
        document.getElementById('errors__global').innerText = 'Ошибка запроса ' + error;
        console.log(error)
    }
}

function showValidationErrorsAddForm(add_form, errors) {
    errors.forEach(err => {
        const field = err[0];
        const message = err[1];

        document.getElementById('errors__global').innerText = '';

        const errorBlock = document.getElementById(`error_${field}`);
        if (errorBlock) {
            errorBlock.innerText = message;
        } else {
            const globalBlock = document.getElementById('errors__global');
            if (globalBlock) {
                globalBlock.innerText += message + '\n';
            }
        }

        const inputField = add_form.querySelector(`#${field}`);
        if (inputField) {
            inputField.classList.add('is-invalid');
        }
    });
}