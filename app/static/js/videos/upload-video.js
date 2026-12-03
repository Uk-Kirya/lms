document.addEventListener('DOMContentLoaded', () => {

    const uploadBtn = document.getElementById('upload-video-btn')

    if (!uploadBtn) return

    const form = document.getElementById('upload-form')

    if (!form) return

    const videoIdInput = form.querySelector('input[name="video_id"]')
    const csrfInput = form.querySelector('input[name="csrf_token"]')
    const videoInput = form.querySelector('input[name="video"]')

    const progressBar = document.getElementById('progress-bar')
    const progressWrapper = document.getElementById('progress-wrapper')

    if (!videoIdInput || !csrfInput || !videoInput || !progressBar) {
        console.error('Не найдены необходимые элементы формы')
        return
    }

    const VIDEO_ID = videoIdInput.value

    uploadBtn.addEventListener('click', () => {

        if (!videoInput.files.length) {
            alert('Выберите видео файл')
            return
        }

        const formData = new FormData()

        formData.append('csrf_token', csrfInput.value)
        formData.append('video', videoInput.files[0])

        const xhr = new XMLHttpRequest()

        /*
        RESET
        */

        progressBar.style.width = '0%'
        progressBar.textContent = '0%'
        progressBar.setAttribute('aria-valuenow', '0')

        progressBar.classList.remove('bg-danger')
        progressBar.classList.add(
            'progress-bar-striped',
            'progress-bar-animated'
        )

        progressWrapper.style.display = 'flex'
        uploadBtn.disabled = true
        uploadBtn.textContent = 'Загрузка...'

        /*
        PROGRESS
        */

        xhr.upload.addEventListener('progress', (e) => {

            if (!e.lengthComputable) return

            const percent = Math.round(
                (e.loaded / e.total) * 100
            )

            progressBar.style.width = percent + '%'

            progressBar.textContent = percent + '%'

            progressBar.setAttribute(
                'aria-valuenow',
                percent.toString()
            )
        })

        /*
        SUCCESS
        */

        xhr.addEventListener('load', () => {

            uploadBtn.disabled = false
            uploadBtn.textContent = 'Загрузить видео'

            if (xhr.status >= 200 && xhr.status < 300) {

                progressBar.style.width = '100%'
                progressBar.textContent = '100%'

                window.location.reload()

                return
            }

            console.error(xhr.responseText)

            progressBar.classList.remove(
                'progress-bar-striped',
                'progress-bar-animated'
            )

            progressBar.classList.add('bg-danger')

            progressBar.textContent = 'Ошибка'
        })

        /*
        ERROR
        */

        xhr.addEventListener('error', () => {

            uploadBtn.disabled = false
            uploadBtn.textContent = 'Загрузить видео'

            progressBar.classList.remove(
                'progress-bar-striped',
                'progress-bar-animated'
            )

            progressBar.classList.add('bg-danger')

            progressBar.textContent = 'Ошибка сети'
        })

        /*
        SEND
        */

        xhr.open(
            'POST',
            `/admin/materials/upload-video/${VIDEO_ID}`
        )

        xhr.send(formData)
    })
})