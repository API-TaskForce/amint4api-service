import { Link } from "react-router";
import { Problem } from "../api/client";
import { ErrorNote, Strip } from "../components/ui";

/** The same page for what is private and for what does not exist. */
export function NotFound({ error }: { error?: unknown }) {
  if (error && !(error instanceof Problem && [404, 422].includes(error.status)))
    return (
      <div className="wrap pt-12">
        <ErrorNote error={error} />
      </div>
    );
  return (
    <Strip
      title="There is nothing here"
      text="It does not exist, or it is private. If it is yours, log in to see it."
    >
      <Link className="btn btn-go" to="/">
        Explore the Datasheets
      </Link>
      <Link className="btn" to="/login">
        Log in
      </Link>
    </Strip>
  );
}
