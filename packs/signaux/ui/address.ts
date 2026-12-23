/** Une adresse qui, sur un téléphone, désignerait le téléphone lui-même. */
export const onlyHere = (host: string) =>
	/^(localhost|.+\.localhost|127\.[\d.]+|0\.0\.0\.0|\[::1?\])$/.test(host);
