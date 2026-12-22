import { useParams } from "react-router-dom";

export default function ComingSoon() {
  const { name } = useParams();
  return (
    <section className="page">
      <h2 className="page-title">{name ? decodeURIComponent(name) : "This section"}</h2>
      <p className="foot">This section is not built in the React UI yet. Use the Streamlit app for it in the meantime.</p>
    </section>
  );
}
