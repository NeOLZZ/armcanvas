import { ArrowLeft, Map } from "lucide-react";
import { useNavigate } from "react-router-dom";

export function NotFoundPage() {
  const navigate = useNavigate();
  return (
    <div className="not-found card">
      <Map size={36} />
      <h1>这个页面还没有开放</h1>
      <p>回到总览，我们会告诉你当前真正可以完成的步骤。</p>
      <button className="button button-primary" onClick={() => navigate("/")}><ArrowLeft size={16} /> 返回总览</button>
    </div>
  );
}
