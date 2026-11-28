# Credits

## Foundation: KodeKloud CKA course

The whole hands-on course in this repository is built on top of, and organised around, the free and open
**[KodeKloud Certified Kubernetes Administrator course repository](https://github.com/kodekloudhub/certified-kubernetes-administrator-course)**
(`kodekloudhub/certified-kubernetes-administrator-course`).

That repository provided the **topic structure and section order** (core concepts → scheduling → logging & monitoring → application lifecycle → cluster maintenance → security → storage → networking → troubleshooting) that the first nine chapters follow, and it was the reference for deciding what a CKA candidate must be able to do by hand.

**What this project is, and is not**

- All missions, stories, objectives, graders, hints, solutions, the Mentor, the CLI, the API and the dashboard are **original work** in this repository.
- **No text, diagrams, manifests or code have been copied** from the KodeKloud repository. At the time of writing that repository does not declare a license, so none of its content is redistributed here.
- This project is **not affiliated with, endorsed by, or sponsored by KodeKloud**. If you would like video lessons and the official explanations to accompany these hands-on labs, go to the source: start with their repository and course.

If you are a maintainer of the KodeKloud repository and would like different or additional attribution, please open an issue and it will be addressed promptly.

## Standards and exam context

- The exam domain weights used in the Curriculum map follow the public Linux Foundation / CNCF CKA curriculum.
- "CKA" and "Certified Kubernetes Administrator" are marks of The Linux Foundation. This project is unaffiliated with the CNCF or The Linux Foundation.

## Software this project stands on

| Project | Used for | License |
|---|---|---|
| [Kubernetes](https://kubernetes.io/) | everything | Apache-2.0 |
| [Kind](https://kind.sigs.k8s.io/) | local multi-node clusters | Apache-2.0 |
| [Podman](https://podman.io/) | container runtime | Apache-2.0 |
| [Calico](https://www.tigera.io/project-calico/) | CNI with NetworkPolicy enforcement | Apache-2.0 |
| [Metrics Server](https://github.com/kubernetes-sigs/metrics-server) | `kubectl top`, HPA | Apache-2.0 |
| [Gateway API](https://gateway-api.sigs.k8s.io/) | Gateway API missions | Apache-2.0 |
| [Helm](https://helm.sh/) | Helm missions | Apache-2.0 |
| [Typer](https://typer.tiangolo.com/), [Rich](https://github.com/Textualize/rich) | CLI | MIT |
| [FastAPI](https://fastapi.tiangolo.com/), [Uvicorn](https://www.uvicorn.org/), [Pydantic](https://docs.pydantic.dev/) | API server and models | MIT / BSD-3 / MIT |
| [PyYAML](https://pyyaml.org/) | mission loading | MIT |
| [React](https://react.dev/), [Vite](https://vitejs.dev/), [Tailwind CSS](https://tailwindcss.com/), [lucide](https://lucide.dev/) | dashboard | MIT / ISC |

Container images used by missions (`nginx`, `busybox`, `curlimages/curl`, …) belong to their respective owners.

## Contributors

See the [GitHub contributors graph](../../graphs/contributors). Thank you to everyone who adds missions.
