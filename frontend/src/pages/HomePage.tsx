import { Link } from "react-router-dom";
import { HOME_CATEGORIES } from "../data/products";

export function HomePage() {
  return (
    <main>
      <section>
        <img
          src="/images/Background.png"
          alt="Common Days Banner"
          className="w-full h-auto block"
        />
      </section>

      <section>
        <img
          src="/images/Descrip.png"
          alt="Descrip Banner"
          className="w-full h-auto block"
        />
      </section>

      <section>
        <Link to="/products" className="block">
          <img
            src="/images/NewVibe.png"
            alt="New Vibe Banner"
            className="w-full h-auto block cursor-pointer transition-opacity duration-200 hover:opacity-95"
          />
        </Link>
      </section>

      <section className="w-full bg-[var(--surface)] py-10 px-6 md:px-12 flex justify-center">
        <video
          className="w-full max-w-[900px] h-auto rounded-2xl block"
          autoPlay
          muted
          loop
          playsInline
          controls
        >
          <source src="/images/vid.mp4" type="video/mp4" />
          Your browser does not support the video tag.
        </video>
      </section>

      <section className="bg-[var(--surface)] py-10 px-6 md:px-12">
        <Link
          to="/products"
          className="group relative block w-fit ml-auto text-[var(--info)] text-[30px] font-extrabold mb-6 transition duration-200 hover:text-[var(--accent)] hover:scale-105"
        >
          Categories
          <span className="absolute -bottom-1 right-0 h-[3px] w-0 bg-[var(--accent-button)] transition-all duration-300 group-hover:w-full" />
        </Link>

        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-5">
          {HOME_CATEGORIES.map((item) => (
            <Link
              key={item.cat}
              to={`/products?cat=${item.cat}`}
              className="group flex flex-col items-center gap-2.5"
            >
              <img
                src={item.img}
                alt={item.label}
                className="w-full aspect-square object-cover bg-[var(--surface-muted)] transition duration-200 group-hover:-translate-y-1.5 group-hover:shadow-[0_10px_24px_rgba(0,0,0,0.08)]"
              />
              <span className="text-sm font-extrabold text-[var(--brand-ink)] transition-colors duration-200 group-hover:text-[var(--accent)]">
                {item.label}
              </span>
            </Link>
          ))}
        </div>
      </section>

      <section>
        <img
          src="/images/Background1.png"
          alt="Background 1"
          className="w-full h-auto block"
        />
      </section>

      <section>
        <img
          src="/images/Background2.png"
          alt="Background 2"
          className="w-full h-auto block"
        />
      </section>
    </main>
  );
}
